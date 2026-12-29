"""Request bodies of the API (SRS §9.3), checked before any endpoint code runs (SEC-08, TC-SEC-09).

Every model refuses unknown fields and wrong JSON types: strict mode does not turn "62" into a number or "true"
into a boolean. A refused body gets 400 E-VAL-001 with a details list [{"field", "issue"}]; a wrong or missing
`language` gets E-VAL-003 (§8.5). The models check the shape only. Rules with their own error code stay where
they were: ranges (E-VAL-002, they depend on the profile), the adult box (E-AUTH-005), the disclaimer version
(E-CONS-002), the clinical codes of the active data version.
"""
from __future__ import annotations

import math
import re
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, WithJsonSchema, field_validator

YesNoNotSure = Literal["YES", "NO", "NOT_SURE"]
Language = Literal["fr", "ar"]


class Body(BaseModel):
    """JSON has no NaN or Infinity, but Python's reader accepts them: numbers must be finite (allow_inf_nan)."""
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)

    @field_validator("*", mode="before")
    @classmethod
    def _valid_text(cls, value):
        """A lone surrogate ("\\ud800") is read by Python but cannot be stored or sent back, so it is refused."""
        for item in value if isinstance(value, list) else (value,):
            if isinstance(item, str):
                try:
                    item.encode("utf-8")
                except UnicodeEncodeError:
                    raise ValueError("text must be valid Unicode") from None
        return value


def _answer_value(value):
    """API-18: "YES" | "NO" | "UNSURE", a number, or an option code. Not a boolean, not null, not a list."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ValueError("must be YES, NO, UNSURE, a number or an option code")
    if isinstance(value, str):
        if len(value) > 40:
            raise ValueError("an answer code has at most 40 characters")
        return value
    try:
        finite = math.isfinite(value)
    except OverflowError:   # an integer too large for a float
        finite = False
    if not finite:
        raise ValueError("must be a finite number")
    return value


AnswerValue = Annotated[object, BeforeValidator(_answer_value),
                        WithJsonSchema({"anyOf": [{"type": "string", "maxLength": 40}, {"type": "number"}]})]


def _iso_date(value: str) -> str:
    """§8.5 dateOfBirth: YYYY-MM-DD in ASCII digits. The calendar and age checks are the profile's (E-VAL-002)."""
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("use YYYY-MM-DD")
    return value


IsoDate = Annotated[str, AfterValidator(_iso_date),
                    WithJsonSchema({"type": "string", "format": "date", "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"})]


# ------------------------------------------------------------------ account (API-01 – API-09)
class ConsentIn(Body):
    granted: bool
    textVersion: str = Field(max_length=20)   # §8.1 Consent.textVersion string(20)


class RegisterIn(Body):
    """API-01. Every field is required (none is marked optional in §9.3); the email and password rules are §8.5."""
    email: str
    password: str
    language: Language
    isAdultConfirmed: bool                    # must be true, else 403 E-AUTH-005 (FR-02)
    consent: ConsentIn                        # granted false → account without health data (FR-03)
    disclaimerVersion: str = Field(max_length=20)


class LoginIn(Body):
    email: str
    password: str


class PasswordResetRequestIn(Body):
    """API-04."""
    email: str


class PasswordResetIn(Body):
    """API-31. The code is accepted as it is written in the message ("1234 5678") or without the space."""
    email: str
    code: str = Field(max_length=40)
    newPassword: str


class RefreshIn(Body):
    refreshToken: str


class LogoutIn(Body):
    refreshToken: str | None = None


class LanguageIn(Body):
    language: Language


class ConsentGrantIn(Body):
    """API-07."""
    textVersion: str = Field(max_length=20)
    granted: bool                             # must be true


class DisclaimerAckIn(Body):
    """API-08: must be the current version, else 400 E-VAL-002 (checked by the endpoint)."""
    version: str = Field(max_length=20)       # §8.1 DisclaimerAck.version string(20)


class PasswordIn(Body):
    """API-09."""
    password: str


# ------------------------------------------------------------------ profiles (API-11, API-14)
class TermItem(Body):
    """Exactly one of the two (checked with the profile, E-VAL-001)."""
    termCode: str | None = Field(None, max_length=40)
    freeText: str | None = None               # 1–100 characters once trimmed (§8.5)


class ProfileIn(Body):
    """API-11. Ranges and the pregnancy rule (FR-12) depend on the relation and age, so the profile code checks them."""
    relation: Literal["SELF", "CHILD"]
    fullName: str
    dateOfBirth: IsoDate
    sex: Literal["F", "M"]
    weightKg: float                           # required (FR-09)
    weightUncertain: bool = False             # CHILD only: "not sure of this weight" → lower band (FR-28)
    heightCm: float | None = None
    smokingStatus: Literal["NEVER", "FORMER", "CURRENT"]
    alcoholUse: Literal["NONE", "OCCASIONAL", "REGULAR"]
    substanceUse: list[str] | None = Field(None, max_length=30)   # FR-44, optional
    pregnancyStatus: YesNoNotSure | None = None
    breastfeedingStatus: YesNoNotSure | None = None
    allergies: list[TermItem] = Field(default_factory=list, max_length=30)
    allergiesNone: bool = False
    conditions: list[TermItem] = Field(default_factory=list, max_length=30)
    conditionsNone: bool = False
    medications: list[TermItem] = Field(default_factory=list, max_length=30)
    medicationsNone: bool = False


class ProfileUpdateIn(ProfileIn):
    """API-14: the same body; the relation may be sent but cannot change. `version` is the one the form was filled
    from (API-13): an outdated form is refused with 409 instead of erasing a newer answer (§8.1, I10-Q3)."""
    relation: Literal["SELF", "CHILD"] | None = None
    version: int = Field(ge=1)


class TermSearchIn(Body):
    """API-30. In a body and not in the address: it can name an illness, and addresses end up in logs (NFR-09)."""
    kind: Literal["ALLERGY", "CONDITION", "MEDICATION"]
    q: str = Field(max_length=100)


# ------------------------------------------------------------------ consultations (API-16 – API-29)
class StartIn(Body):
    """API-16, plus the weight re-confirmed on SCR-15 (same range as the profile)."""
    profileId: str = Field(max_length=64)
    pregnancyReconfirmed: YesNoNotSure | None = None
    weightKg: float | None = None
    weightUncertain: bool | None = None


class DescriptionIn(Body):
    """API-27: 1–1,000 characters once trimmed (checked by the consultation, E-VAL-001)."""
    text: str


class ConfirmItem(Body):
    questionCode: str = Field(max_length=40)
    confirmed: bool


class ConfirmationsIn(Body):
    """API-28: omitted items count as rejected; an empty list rejects them all."""
    items: list[ConfirmItem] = Field(max_length=50)


class AnswerIn(Body):
    """API-18."""
    questionCode: str = Field(max_length=40)
    value: AnswerValue


class EmptyIn(Body):
    """API-20: the request is `{}`."""
