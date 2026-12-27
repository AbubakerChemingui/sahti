"""The lists of illnesses, allergies and medicines, and the health profiles (API-10 – API-15, API-30)."""
from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter
from fastapi.responses import Response

from app import clock, profiles
from app.errors import fail, invalid
from app.gates import ANY_ROLE, PATIENT, PATIENT_WRITE
from app.responses import ProfileCreatedOut, ProfileOut, ProfilesOut, TermSearchOut, TermsOut, VersionOut
from app.schemas import ProfileIn, ProfileUpdateIn, TermSearchIn
from app.state import API, Api
from app.store import expire_old, load_profile, load_profile_version, unfinished
from app.terms import close_names, common_first, matched_name, recognise, search

router = APIRouter(prefix="/api/v1")


def shown_term(term, language: str, q: str = "") -> dict:
    return {"code": term.code, "label": term.label[language], "checked": term.checked, "quick": term.quick,
            "match": matched_name(term, q, language)}


@router.get("/reference/terms", responses={200: {"model": TermsOut}})
def terms(kind: Literal["ALLERGY", "CONDITION", "MEDICATION"], user=ANY_ROLE, api: Api = API):
    """API-10: at most 50 items, the common ones first, labels in the user's language."""
    snap = api.need_data()
    listed = common_first([t for t in snap.terms.values() if t.kind == kind])
    return {"dataVersion": snap.version, "items": [shown_term(t, user["language"]) for t in listed[:50]]}


@router.post("/reference/terms/search", responses={200: {"model": TermSearchOut}})
def search_terms(body: TermSearchIn, user=ANY_ROLE, api: Api = API):
    """API-30: the terms a typed text can name. `items` contain it; `recognised` is what the profile would save for
    it as it is typed; `close` is what the user may have meant, when nothing else is found."""
    snap, language = api.need_data(), user["language"]
    items = search(snap.names, snap.terms, body.kind, body.q)
    found = [snap.terms.get(i.get("termCode", "")) for i in recognise(snap.names, body.kind, body.q)]
    groups = {"items": items[:50], "recognised": found if all(found) else [],
              "close": [] if items else close_names(snap.names, snap.terms, body.kind, body.q)}
    return {"dataVersion": snap.version,
            **{name: [shown_term(t, language, body.q) for t in group] for name, group in groups.items()}}


@router.get("/profiles", responses={200: {"model": ProfilesOut}})
def list_profiles(user=PATIENT, api: Api = API):
    snap = api.need_data()
    expire_old(api, user)
    rows = api.db.all("SELECT * FROM profiles WHERE user_id = ? ORDER BY created_at", (user["id"],))
    items = []
    for row in rows:
        data = api.open_profile(row)
        expired = api.db.all("SELECT id, started_at FROM consultations WHERE profile_id = ? AND status = 'ABANDONED' "
                             "AND expiry_notified = 0", (row["id"],))
        api.db.execute("UPDATE consultations SET expiry_notified = 1 WHERE profile_id = ? AND status = 'ABANDONED'",
                       (row["id"],))
        items.append({**profiles.summary(row["id"], data, snap),
                      "expiredConsultations": [{"consultationId": e["id"], "startedAt": e["started_at"]}
                                               for e in expired],
                      "missingAnswers": profiles.missing_answers(data),
                      "unfinishedConsultation": unfinished(api, row["id"]) is not None})
    return {"items": items}


@router.post("/profiles", status_code=201, responses={201: {"model": ProfileCreatedOut}})
def create_profile(body: ProfileIn, user=PATIENT_WRITE, api: Api = API):
    """API-11 (consent checked by PATIENT_WRITE before the body)."""
    clean = profiles.validate(body.model_dump(), api.need_data())
    profile_id, now = uuid.uuid4().hex, clock.iso(clock.now())
    with api.db.transaction() as tx:   # one statement, so two saves at the same moment cannot both add an own profile
        added = tx.execute("INSERT INTO profiles SELECT ?, ?, ?, ?, 1, ?, ? WHERE ? <> 'SELF' OR NOT EXISTS "
                           "(SELECT 1 FROM profiles WHERE user_id = ? AND relation = 'SELF')",
                           (profile_id, user["id"], clean["relation"],
                            api.seal_profile(clean, profile_id, user["id"]), now, now, clean["relation"],
                            user["id"])).rowcount
    if added != 1:
        fail("E-VAL-001", 400, "you already have your own profile")
    return {"profileId": profile_id, "version": 1, **profiles.summary(profile_id, clean, api.snap)}


@router.get("/profiles/{profile_id}", responses={200: {"model": ProfileOut}})
def get_profile(profile_id: str, user=PATIENT, api: Api = API):
    profile, version = load_profile_version(api, user, profile_id)
    snap = api.need_data()
    profile = profiles.with_labels(profiles.recognised(profile, snap), snap, user["language"])
    return {"profileId": profile_id, "version": version, **profile}


@router.put("/profiles/{profile_id}", responses={200: {"model": VersionOut}})
def update_profile(profile_id: str, body: ProfileUpdateIn, user=PATIENT_WRITE, api: Api = API):
    """API-14: the same body as API-11; the relation cannot change. `version` is the one the form was filled from:
    a form opened before another device saved is refused, so it cannot erase an allergy added there (I10-Q3)."""
    old, version = load_profile_version(api, user, profile_id)
    if body.relation is not None and body.relation != old["relation"]:
        invalid("relation", "cannot be changed")
    if body.version != version:
        fail("E-CONS-007", 409, "the profile changed since this version was read")
    clean = profiles.validate(body.model_dump(), api.need_data(), saved=old)
    data = api.seal_profile(clean, profile_id, user["id"])
    with api.db.transaction() as tx:   # the version is checked again, for two saves at the same moment
        saved = tx.execute("UPDATE profiles SET data_enc = ?, version = ?, updated_at = ? WHERE id = ? AND version = ?",
                           (data, version + 1, clock.iso(clock.now()), profile_id, version)).rowcount
    if saved != 1:
        fail("E-CONS-007", 409, "the profile changed while it was being saved")
    return {"version": version + 1}


@router.delete("/profiles/{profile_id}", status_code=204)
def delete_profile(profile_id: str, user=PATIENT, api: Api = API):
    """API-15: the profile and its consultations, in one transaction."""
    load_profile(api, user, profile_id)
    with api.db.transaction() as tx:
        tx.execute("DELETE FROM idempotency_keys WHERE consultation_id IN "
                   "(SELECT id FROM consultations WHERE profile_id = ?)", (profile_id,))
        tx.execute("DELETE FROM consultations WHERE profile_id = ?", (profile_id,))
        tx.execute("DELETE FROM profiles WHERE id = ?", (profile_id,))
    return Response(status_code=204)
