"""Audit events (SRS §8.1 AuditEvent, SEC-14, FR-40, ADR 0007): what was done, never with personal data."""
from __future__ import annotations

import hashlib
import hmac
import json
import uuid

from app import clock

CONSENT_VERSION, DISCLAIMER_VERSION = "c-1", "d-1"   # the texts shown today (FR-03, FR-05)


def write_audit(tx, actor_type: str, actor_hash: str | None, action: str, entity_type: str | None = None,
                entity_ref: str | None = None, summary: dict | None = None,
                created_at: str | None = None) -> None:
    """FR-40 / SEC-14: one AuditEvent. Called inside the caller's transaction, so a failure here rolls the action
    back. The summary holds codes, counts and hashes only — never personal data (P1, §8.8). `created_at` lets the
    API pass its own clock."""
    tx.execute("INSERT INTO audit_events (actor_type, actor_hash, action, entity_type, entity_ref, summary, created_at) "
               "VALUES (?, ?, ?, ?, ?, ?, ?)",
               (actor_type, actor_hash, action, entity_type, entity_ref,
                json.dumps(summary, ensure_ascii=False, sort_keys=True) if summary is not None else None,
                created_at or clock.iso(clock.now())))


def actor_hash(user) -> str:
    """AuditEvent.actorHash (§8.1): HMAC of the account id with the account's own audit key."""
    return hmac.new(user["audit_key"].encode(), user["id"].encode(), hashlib.sha256).hexdigest()


def record(tx, action: str, actor=None, entity_type: str | None = None, entity_ref: str | None = None,
           summary: dict | None = None, actor_type: str = "USER") -> None:
    """SEC-14 / §8.1: one AuditEvent, in the caller's transaction. With `actor` (the account's row), actorHash is
    the HMAC of the account id with the account's own audit key. The key goes with the account (FR-04), so its
    events can then no longer be linked to anyone. The summary holds codes and versions only (P1, §8.8)."""
    write_audit(tx, actor_type, actor_hash(actor) if actor is not None else None, action, entity_type,
                entity_ref, summary, clock.iso(clock.now()))


def consent_event(tx, user, text_version: str, language: str) -> str:
    """SEC-14 CONSENT_GRANTED (FR-03); returns the consentId. Only the current text version is written as sent,
    any other as UNKNOWN, so nothing a caller typed reaches the audit log.
    TODO(abubaker): the SRS does not say whether a consent to another text version should be refused."""
    consent_id = uuid.uuid4().hex
    record(tx, "CONSENT_GRANTED", user, "Consent", consent_id,
           {"textVersion": text_version if text_version == CONSENT_VERSION else "UNKNOWN", "language": language})
    return consent_id


def disclaimer_event(tx, user) -> str:
    """SEC-14 DISCLAIMER_ACK (FR-05); returns the ackId."""
    ack_id = uuid.uuid4().hex
    record(tx, "DISCLAIMER_ACK", user, "DisclaimerAck", ack_id, {"version": DISCLAIMER_VERSION})
    return ack_id
