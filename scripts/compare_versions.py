"""Proof that a refactor changes nothing: the same random visits, replayed on two versions of the server.

    git worktree add ../before <commit>
    python scripts/compare_versions.py ../before .                 # 300 visits
    python scripts/compare_versions.py ../before . --visits 50 --seed 7

A visit is one person: an account, profiles, consultations, mistakes, retries, a forgotten password, sometimes the
deletion of everything. The random choices depend only on the seed and on the replies, so both versions get the same
requests for as long as they answer the same. Every status, header and reply is compared. Ids and tokens are random, so
their order of appearance is compared instead; the clock is a fake one that moves by a second a request, the same for both.
Nothing leaves the machine.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import random
import re
import subprocess
import sys
import tempfile
import warnings
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HEADERS = ("cache-control", "content-security-policy", "content-type", "referrer-policy", "retry-after", "x-content-type-options",
           "x-frame-options", "strict-transport-security", "permissions-policy")
WORDS = ["J'ai le nez qui coule, j'éternue et je tousse depuis 2 jours", "J'ai mal à la gorge et de la fièvre, je ne tousse pas",
         "J'ai la diarrhée depuis hier et du sang dans les selles", "عندي سيلان في الأنف وعطاس", "J'ai mal à la tête comme un bandeau",
         "j'ai mal dans la poitrine et je respire mal", "Des brûlures d'estomac après les repas", "bonjour", "", "x" * 1001]
TERMS = ["Doliprane 500 mg", "HTA", "aspirine", "péniciline", "asthme", "السكري", "Oméprazole", "quelque chose", "grossesse", ""]
IDS = re.compile(r"[\w-]{20,}\.[\w-]{20,}\.[\w-]{20,}|[\w-]{40,}|[0-9a-f]{32}|[0-9a-f]{16}")   # tokens, hashes, ids, traces


class Clock(datetime):
    """Stands in for `datetime` in every module of the app."""
    moment = datetime.combine(date.today(), datetime.min.time(), timezone.utc) + timedelta(hours=8)

    @classmethod
    def now(cls, tz=None):
        return cls.moment


class Replay:
    """Walks the visits on one version, and keeps what it answered."""

    def __init__(self, seed: int, out):
        from fastapi.testclient import TestClient

        from app.main import create_app
        self.client = TestClient(create_app(), raise_server_exceptions=False)
        self.pick, self.out, self.names = random.Random(seed), out, {}
        for name, module in list(sys.modules.items()):
            if name.split(".")[0] == "app" and hasattr(module, "datetime"):
                module.datetime = Clock

    def same(self, text: str) -> str:
        return IDS.sub(lambda m: f"<{self.names.setdefault(m.group(0), len(self.names) + 1)}>", text)

    def send(self, method: str, path: str, body=None, head=None, **kwargs):
        Clock.moment += timedelta(seconds=1)
        reply = self.client.request(method, "/api/v1" + path, json=body, headers=head, **kwargs)
        shown = {name: reply.headers[name] for name in HEADERS if name in reply.headers}
        self.out.write(json.dumps([method, self.same(path), reply.status_code, shown, self.same(reply.text)], ensure_ascii=False) + "\n")
        try:
            return reply.json()
        except ValueError:
            return {}

    def sometimes(self, share: float) -> bool:
        return self.pick.random() < share

    # ------------------------------------------------------------------ one person
    def visit(self, number: int) -> None:
        pick = self.pick
        language = pick.choice(["fr", "ar"])
        account = {"email": f"visit{number}@example.tn", "password": f"correct-horse-{number}", "language": language,
                   "isAdultConfirmed": True, "consent": {"granted": not self.sometimes(0.1), "textVersion": "c-1"}, "disclaimerVersion": "d-1"}
        if self.sometimes(0.2):   # a form with a mistake first
            wrong = pick.choice([{"email": "not-an-email"}, {"password": "short"}, {"password": "password123"}, {"language": "en"},
                                 {"isAdultConfirmed": False}, {"disclaimerVersion": "d-0"}, {"extra": 1}])
            self.send("POST", "/auth/register", {**account, **wrong}, {"Accept-Language": language})
        reply = self.send("POST", "/auth/register", account)
        head = {"Authorization": "Bearer " + reply["accessToken"]}
        if self.sometimes(0.1):
            self.send("POST", "/auth/register", account)
        for path in pick.sample(["/me", "/profiles", "/reference/terms?kind=ALLERGY", "/health", "/reference/terms?kind=WHAT"], 2):
            self.send("GET", path, head=head)
        if not account["consent"]["granted"]:
            self.send("POST", "/profiles", self.profile("SELF"), head)
            self.send("POST", "/me/consent", {"textVersion": pick.choice(["c-1", "c-9"]), "granted": True}, head)
        self.send("POST", "/me/disclaimer-ack", {"version": pick.choice(["d-1", "d-1", "d-0"])}, head)
        profiles = [self.edited(head, relation) for relation in pick.choice([["SELF"], ["SELF", "CHILD"], ["CHILD"], ["SELF", "SELF"]])]
        for profile in [p for p in profiles if p]:
            for _ in range(pick.choice([1, 1, 2])):
                path = self.consultation(head, profile)
                if path and self.sometimes(0.2):   # back the next day: signed out, and an unfinished consultation has expired
                    Clock.moment += timedelta(hours=25)
                    self.send("GET", "/profiles", head=head)
                    reply = self.send("POST", "/auth/login", {"email": account["email"], "password": account["password"]})
                    head = {"Authorization": "Bearer " + reply["accessToken"]}
                    self.send("GET", path, head=head)
            self.send("GET", f"/profiles/{profile}/consultations?page={pick.choice([1, 1, 2, 0])}", head=head)
        self.leave(account, reply, head, [p for p in profiles if p])

    def profile(self, relation: str) -> dict:
        pick, child = self.pick, relation == "CHILD"
        sex, year = pick.choice("FM"), date.today().year
        body = {"relation": relation, "fullName": pick.choice(["Amel", "سامي", "Jean-Luc O'Neil"]), "sex": sex,
                "dateOfBirth": f"{year - (pick.randint(0, 17) if child else pick.randint(19, 90))}-01-{pick.randint(1, 9):02}",
                "weightKg": pick.choice([3.5, 11, 18.4, 25, 39.9]) if child else pick.choice([45, 62.55, 78, 130]),
                "smokingStatus": pick.choice(["NEVER", "FORMER", "CURRENT"]), "alcoholUse": pick.choice(["NONE", "OCCASIONAL", "REGULAR"])}
        if child:
            body["weightUncertain"] = self.sometimes(0.3)
        if sex == "F" and not self.sometimes(0.1):
            body.update(pregnancyStatus=pick.choice(["YES", "NO", "NOT_SURE"]), breastfeedingStatus=pick.choice(["YES", "NO", "NOT_SURE"]))
        for kind in ("allergies", "conditions", "medications"):
            items = [{"freeText": pick.choice(TERMS)} for _ in range(pick.choice([0, 0, 0, 1, 2]))]
            body.update({kind: items, kind + "None": not items})
        return {**body, **(pick.choice([{"weightKg": 900}, {"dateOfBirth": "2030-01-01"}, {"heightCm": 12}, {"fullName": " "}, {"sex": "X"},
                                        {"weightKg": "62"}, {"allergiesNone": False, "allergies": []}]) if self.sometimes(0.15) else {})}

    def edited(self, head: dict, relation: str) -> str | None:
        """A new profile, sometimes changed after. None when it was refused."""
        body = self.profile(relation)
        profile_id = self.send("POST", "/profiles", body, head).get("profileId")
        if profile_id and self.sometimes(0.4):
            shown = self.send("GET", f"/profiles/{profile_id}", head=head)
            for version in (shown.get("version", 1), 1):   # the second time from an outdated form
                self.send("PUT", f"/profiles/{profile_id}", {**self.profile(relation), "version": version}, head)
            self.send("POST", "/reference/terms/search", {"kind": self.pick.choice(["ALLERGY", "CONDITION", "MEDICATION"]),
                                                          "q": self.pick.choice(TERMS)}, head)
        return profile_id

    def consultation(self, head: dict, profile_id: str) -> str | None:
        pick = self.pick
        reply = self.send("POST", "/consultations", {"profileId": profile_id, "weightKg": pick.choice([None, None, None, 24, 70]),
                                                     "pregnancyReconfirmed": pick.choice(["YES", "NO", "NOT_SURE", None])}, head)
        if "consultationId" not in reply:
            return None
        path, sick = f"/consultations/{reply['consultationId']}", pick.random() * 0.4
        for _ in range(70):
            step = reply.get("step") or self.send("GET", path, head=head).get("step") or {}
            if step.get("type") not in ("QUESTION", "CONFIRM_CONVERTED") or self.sometimes(0.03):   # some leave before the end
                break
            reply = self.one_step(head, path, step, sick)
        self.send("GET", path, head=head)
        self.send("GET", path + "/result", head=head)
        self.send("POST", path + "/acknowledgement", pick.choice([{}, None]), head)
        self.send("GET", path + "/result", head=head)
        return path

    def one_step(self, head: dict, path: str, step: dict, sick: float) -> dict:
        pick = self.pick
        if step["type"] == "CONFIRM_CONVERTED":
            if self.sometimes(0.2):   # an answer before the confirmation is refused
                self.send("POST", path + "/answers", {"questionCode": "Q_FEVER", "value": "NO"}, self.key(head))
            items = [{"questionCode": c["questionCode"], "confirmed": self.sometimes(0.8)} for c in step["converted"]]
            return self.send("POST", path + "/description/confirmations", {"items": items}, self.key(head))
        if step["canDescribe"] and self.sometimes(0.6):
            return self.send("POST", path + "/description", {"text": pick.choice(WORDS)}, head)
        code = step["question"]["code"]
        number = step["question"]["answerType"] == "NUMBER"
        value = pick.choice([1, 2, 5, 40, 400]) if number else "YES" if self.sometimes(sick) else pick.choice(["NO"] * 5 + ["UNSURE"])
        if self.sometimes(0.05):
            self.send("POST", path + "/answers", pick.choice([{"questionCode": "Q_NOPE", "value": "YES"}, {}, {"questionCode": code, "value": "MAYBE"}]),
                      pick.choice([head, self.key(head)]))
        key = self.key(head)
        reply = self.send("POST", path + "/answers", {"questionCode": code, "value": value}, key)
        if self.sometimes(0.05):   # sent again, then another answer under the same key
            self.send("POST", path + "/answers", {"questionCode": code, "value": value}, key)
            self.send("POST", path + "/answers", {"questionCode": code, "value": "UNSURE"}, key)
        if self.sometimes(0.05):
            reply = self.send("POST", path + "/answers/undo", None, pick.choice([head, self.key(head)]))
        return reply

    def key(self, head: dict) -> dict:
        return {**head, "Idempotency-Key": f"{self.pick.getrandbits(128):032x}"}

    def leave(self, account: dict, reply: dict, head: dict, profiles: list) -> None:
        """What may come after: another person's id, a new token, a forgotten password, the deletion."""
        if profiles:
            other = self.send("POST", "/auth/register", {**account, "email": "o" + account["email"]})
            stranger = {"Authorization": "Bearer " + other["accessToken"]}
            for method in ("GET", "DELETE"):
                self.send(method, f"/profiles/{profiles[0]}", head=stranger)
            self.send("POST", "/consultations", {"profileId": profiles[0]}, stranger)
        if self.sometimes(0.3):
            self.send("PATCH", "/me", {"language": self.pick.choice(["fr", "ar", "de"])}, head)
        if self.sometimes(0.3):
            for _ in range(2):   # a refresh token works once
                self.send("POST", "/auth/refresh", {"refreshToken": reply["refreshToken"]})
        if self.sometimes(0.3):
            self.send("POST", "/auth/password-reset-requests", {"email": account["email"]})
            for code in ("0000 0000", self.code(account["email"])):
                self.send("POST", "/auth/password-resets", {"email": account["email"], "code": code, "newPassword": "another-horse-9"})
            for password in (account["password"], "another-horse-9"):
                self.send("POST", "/auth/login", {"email": account["email"], "password": password})
        last = self.send("POST", "/auth/login", {"email": account["email"], "password": account["password"]})
        head = {"Authorization": "Bearer " + last.get("accessToken", "none")}
        for method, path, body in self.pick.sample([("DELETE", "/me", {"password": "wrong"}), ("DELETE", "/me", {"password": account["password"]}),
                                                    ("POST", "/auth/logout", {}), ("GET", "/admin/audit-log", None), ("GET", "/nowhere", None),
                                                    *[("DELETE", f"/profiles/{p}", None) for p in profiles]], 3):
            self.send(method, path, body, head)
        self.send("GET", "/me", head=head)

    def code(self, email: str) -> str:
        """The code of the newest message to this address (no mailbox is set: the messages are files)."""
        files = sorted(Path(os.environ["SAHTI_REPLAY_DIR"], "outbox").iterdir(), key=lambda f: f.stat().st_mtime_ns)
        text = next(t for t in (f.read_text(encoding="utf-8") for f in reversed(files)) if t.split("\n")[0].endswith(" " + email))
        return re.search(r"\d{4} \d{4}", text).group(0)

    # ------------------------------------------------------------------ the administrator, once
    def administrator(self, tree: Path) -> None:
        account = {"email": "admin@example.tn", "password": "correct-horse-admin", "language": "fr", "isAdultConfirmed": True,
                   "consent": {"granted": True, "textVersion": "c-1"}, "disclaimerVersion": "d-1"}
        self.send("POST", "/auth/register", account)
        api = self.client.app.state.api
        with api.db.transaction() as tx:
            tx.execute("UPDATE users SET role = 'ADMIN' WHERE id = (SELECT id FROM users ORDER BY created_at DESC, rowid DESC LIMIT 1)")
        head = {"Authorization": "Bearer " + self.send("POST", "/auth/login", {k: account[k] for k in ("email", "password")})["accessToken"]}
        for query in ("", "?page=2", "?action=DANGER_NOTICE", "?from=2020-01-01&to=2020-01-02", "?from=nonsense", "?page=0"):
            self.send("GET", "/admin/audit-log" + query, head=head)
        self.send("GET", "/profiles", head=head)   # an administrator reads no patient data
        for bundle in ("demo_v1", None):
            files = [("files", (f.name, f.read_bytes(), "text/csv")) for f in sorted((tree / "backend/clinical_data/demo_v1").glob("*.csv"))]
            done = self.send("POST", "/admin/clinical-data/imports", head=head, files=files if bundle else files[:2])
            if "importId" in done:
                for method, end in (("GET", ""), ("POST", "/activate"), ("POST", "/activate")):
                    self.send(method, f"/admin/clinical-data/imports/{done['importId']}{end}", head=head)


def replay(tree: Path, out: Path, visits: int, seed: int) -> None:
    sys.path.insert(0, str(tree / "backend"))
    logging.disable(logging.CRITICAL)
    warnings.simplefilter("ignore")
    with out.open("w", encoding="utf-8") as lines:
        person = Replay(seed, lines)
        for number in range(visits):
            person.visit(number)
        person.administrator(tree)
        person.visit(visits)   # once more, on the data that the administrator activated


def compare(before: Path, after: Path, visits: int, seed: int) -> int:
    folder, answers = Path(tempfile.mkdtemp()), []
    for name, tree in (("before", before), ("after", after)):
        place = folder / name
        place.mkdir()
        env = {**os.environ, "SAHTI_DATABASE_URL": f"sqlite:///{place / 'replay.db'}", "SAHTI_REPLAY_DIR": str(place), "SAHTI_SCRYPT_N": "1024",
               "SAHTI_PUBLIC_DEPLOYMENT": "false", "SAHTI_AUTH_REQUESTS_PER_MINUTE": "1000000", "SAHTI_USER_REQUESTS_PER_MINUTE": "1000000",
               "SAHTI_CONSULTATIONS_PER_HOUR": "1000000", "PYTHONHASHSEED": "0"}
        subprocess.run([sys.executable, __file__, str(tree), str(place / "answers"), "--replay", "--visits", str(visits), "--seed", str(seed)],
                       check=True, env=env)
        answers.append([json.loads(line) for line in (place / "answers").read_text(encoding="utf-8").splitlines()])
    old, new = answers
    different = [(a, b) for a, b in zip(old, new, strict=False) if a != b]
    for a, b in different[:3]:
        old_text, new_text = json.dumps(a, ensure_ascii=False), json.dumps(b, ensure_ascii=False)
        at = max(0, next((i for i, (x, y) in enumerate(zip(old_text, new_text, strict=False)) if x != y), 0) - 80)
        print(a[0], a[1], f"\n  before: …{old_text[at:at + 300]}\n  after:  …{new_text[at:at + 300]}\n")
    paths = Counter((m, re.sub(r"<\d+>", "{id}", p.split("?")[0])) for m, p, *_ in old)
    print(f"{visits + 1} visits, {len(old)} requests to {len(paths)} endpoints, replies {dict(sorted(Counter(a[2] for a in old).items()))}")
    same = not different and len(old) == len(new)
    print("Every reply is the same." if same else f"DIFFERENT: {len(different)} replies, {len(old)} requests before and {len(new)} after.")
    return 0 if same else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--visits", type=int, default=300)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--replay", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.replay:
        replay(args.before.resolve(), args.after, args.visits, args.seed)
    else:
        sys.exit(compare(args.before, args.after, args.visits, args.seed))
