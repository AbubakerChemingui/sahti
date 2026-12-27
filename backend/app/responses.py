"""Replies of the API (SRS §9.3, NFR-19a), for the OpenAPI contract only (`docs/api/openapi.json`, ADR 0008).

The endpoints list these models in `responses=`, so the contract documents every reply, while the replies are still
sent as the code builds them: nothing is filtered or checked again at run time. The contract tests
(`test_openapi_contract.py`) check real replies against these models. `extra="forbid"` makes any field the contract
does not document a failure.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, WithJsonSchema


def _timestamp(value: str) -> str:
    """The tests check that a time is ISO 8601 with its offset; replies are never checked at run time."""
    if datetime.fromisoformat(value).tzinfo is None:
        raise ValueError("a time needs its UTC offset")
    return value


def _date(value: str) -> str:
    date.fromisoformat(value)
    return value


Timestamp = Annotated[str, AfterValidator(_timestamp), WithJsonSchema({"type": "string", "format": "date-time"})]
IsoDate = Annotated[str, AfterValidator(_date), WithJsonSchema({"type": "string", "format": "date"})]
Language = Literal["fr", "ar"]
YesNoNotSure = Literal["YES", "NO", "NOT_SURE"]
DataStatus = Literal["DRAFT", "VALIDATED"]   # the clinical data's review status (NFR-23)
Status = Literal["IN_PROGRESS", "AWAITING_ACK", "COMPLETED", "ABANDONED"]
PendingStep = Literal["NONE", "DANGER_CONFIRMATION", "CONVERTED_CONFIRMATION"]
ResultType = Literal["ILLNESS", "UNCERTAIN", "REFERRAL_AGE", "REFERRAL_OUT_OF_SCOPE", "REFERRAL_DANGER",
                     "REFERRAL_FAILURE"]


class Out(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ------------------------------------------------------------------ errors (SRS §9.1, §14)
class ErrorDetail(Out):
    field: str              # a dotted path such as allergies.0.freeText
    issue: str              # in plain words; never the value sent


class ActivationRefusal(Out):
    """API-24, E-DATA-003: the FR-39 check that failed, and its problems."""
    failedCheck: Literal["VALIDATION", "ALREADY_ACTIVE", "DRAFT_IN_PUBLIC_DEPLOYMENT", "SUITE_COVERAGE",
                         "MODEL_COMPATIBILITY", "SAFETY_SUITE"]
    problems: list[dict[str, Any]]


class ErrorBody(Out):
    code: str               # SRS §14, e.g. E-VAL-001
    message: str            # in the user's language
    traceId: str            # also in the X-Trace-Id header
    detail: str | None = None
    details: list[ErrorDetail] | ActivationRefusal | None = None


class ErrorOut(Out):
    """Every error has this body (SRS §9.1)."""
    error: ErrorBody


# ------------------------------------------------------------------ health and account (API-01 – API-09, API-26)
class HealthOut(Out):
    status: Literal["ok"]
    activeDataVersion: str | None
    dataStatus: DataStatus | None
    modelVersion: str


class TokensOut(Out):
    accessToken: str        # JWT, 15 minutes
    refreshToken: str       # 30 days, replaced at each use
    expiresIn: int          # seconds


class RegisterOut(TokensOut):
    userId: str
    consentActive: bool


class PasswordResetRequestedOut(Out):
    """API-04: the same reply whether the email has an account or not."""
    codeValidMinutes: int
    delivery: Literal["EMAIL", "OUTBOX"]   # OUTBOX: no mailbox is set, the message is in a folder on the server


class MeOut(Out):
    userId: str
    email: str
    language: Language
    consentActive: bool
    disclaimerVersionAcknowledged: str | None
    currentDisclaimerVersion: str


class LanguageOut(Out):
    language: Language


class ConsentOut(Out):
    consentId: str
    grantedAt: Timestamp


class DisclaimerAckOut(Out):
    ackId: str


# ------------------------------------------------------------------ reference data and profiles (API-10 – API-15)
class Term(Out):
    code: str
    label: str              # in the user's language
    checked: bool           # false: recognised, but no medicine is shown until a pharmacist has classified it
    quick: bool             # one of the common ones, shown before anything is typed
    match: str | None       # the brand or other name that `q` found, when the label does not show it


class TermsOut(Out):
    dataVersion: str
    items: list[Term]       # at most 50


class TermSearchOut(TermsOut):
    recognised: list[Term]  # what a profile would save for `q` typed as it is; empty if a part is not recognised
    close: list[Term]       # when nothing is found: names written almost like `q`, for the user to choose


class ProfileCard(Out):
    profileId: str
    relation: Literal["SELF", "CHILD"]
    fullName: str
    ageYears: int
    ageMonths: int
    sex: Literal["F", "M"]
    eligible: bool                  # 2 years or older (FR-14)
    uncodedItems: int               # items typed as free text, which the rules cannot check
    needsPregnancyCheck: bool
    isChild: bool


class ExpiredConsultation(Out):
    consultationId: str
    startedAt: Timestamp


class ProfileListItem(ProfileCard):
    expiredConsultations: list[ExpiredConsultation]   # reported once (FR-23)
    missingAnswers: list[Literal["allergies", "conditions", "medications", "pregnancyStatus", "breastfeedingStatus"]]
    unfinishedConsultation: bool                      # starting again resumes it (FR-13)


class ProfilesOut(Out):
    items: list[ProfileListItem]


class ProfileCreatedOut(ProfileCard):
    version: int


class TermItemOut(Out):
    """Exactly one of termCode and freeText. label and checked come with a code that the active data has."""
    termCode: str | None = None
    freeText: str | None = None
    label: str | None = None
    checked: bool | None = None


class ProfileOut(Out):
    profileId: str
    version: int                    # to send back with an update (API-14)
    relation: Literal["SELF", "CHILD"]
    fullName: str
    dateOfBirth: IsoDate
    sex: Literal["F", "M"]
    weightKg: float
    weightUncertain: bool
    heightCm: float | None
    smokingStatus: Literal["NEVER", "FORMER", "CURRENT"]
    alcoholUse: Literal["NONE", "OCCASIONAL", "REGULAR"]
    substanceUse: list[str] | None = None        # null when not answered; absent from profiles saved before FR-44
    pregnancyStatus: YesNoNotSure | None = None  # only for women aged 12–55 (FR-12)
    breastfeedingStatus: YesNoNotSure | None = None
    allergies: list[TermItemOut]
    allergiesNone: bool
    conditions: list[TermItemOut]
    conditionsNone: bool
    medications: list[TermItemOut]
    medicationsNone: bool


class VersionOut(Out):
    version: int


# ------------------------------------------------------------------ consultations (API-16 – 21, API-27 – 29)
class DangerNotice(Out):
    """FR-17 / FR-18: kept on every later step and on the result."""
    level: Literal["URGENT", "EMERGENCY"]
    message: str
    signCodes: list[str]
    signMessages: list[str]         # the same signs in words, in the consultation's language
    newSigns: list[str]             # raised by the last step: shown once
    emergencyNumbers: list[int] | None = None   # EMERGENCY only: 190 and 198


class QuestionView(Out):
    code: str
    text: str
    answerType: Literal["YES_NO_UNSURE", "NUMBER"]
    min: float | None
    max: float | None
    unit: str
    important: bool                 # a danger sign to confirm


class ConvertedItem(Out):
    """An answer read from the user's own words, to confirm (FR-42)."""
    questionCode: str
    value: str | float
    label: str


class Step(Out):
    """What the app shows next: a QUESTION, the converted answers to confirm (CONFIRM_CONVERTED) or the RESULT."""
    type: Literal["QUESTION", "CONFIRM_CONVERTED", "RESULT"]
    status: Status
    pendingStep: PendingStep
    dangerNotice: DangerNotice | None
    question: QuestionView | None = None          # QUESTION
    index: int | None = None                      # QUESTION: its number, from 1
    canUndo: bool | None = None                   # QUESTION
    canDescribe: bool | None = None               # QUESTION: own words are possible before the first answer
    converted: list[ConvertedItem] | None = None  # CONFIRM_CONVERTED


class ConsultationOut(Out):
    consultationId: str
    status: Status
    pendingStep: PendingStep
    dataStatus: DataStatus
    step: Step


class AnswerRef(Out):
    seq: int
    questionCode: str


class ConsultationStateOut(Out):
    """API-17. An expired consultation has only its id and the status ABANDONED."""
    consultationId: str
    status: Status
    pendingStep: PendingStep | None = None
    dataStatus: DataStatus | None = None
    step: Step | None = None
    answers: list[AnswerRef] | None = None


class DangerConfirmation(Out):
    dangerSignCode: str
    question: QuestionView


class DescriptionOut(ConsultationOut):
    """API-27: danger words found → their questions first; else the converted answers, or a fallback to questions."""
    dangerConfirmations: list[DangerConfirmation] | None = None
    converted: list[ConvertedItem] | None = None
    fallback: bool | None = None


class Labelled(Out):
    code: str
    label: str


class Remedy(Out):
    code: str
    label: str
    instructions: str


class Medicine(Out):
    code: str
    label: str
    dose: str
    schedule: str
    limits: str
    timesPerDay: int
    moments: list[str]
    meal: str
    minHoursBetween: int
    maxDays: int


class Exclusion(Out):
    code: str
    label: str
    reason: str


class ResultOut(Out):
    """API-19, in the user's language. Remedies come before medicines (FR-45)."""
    consultationId: str
    status: Literal["AWAITING_ACK", "COMPLETED"]    # a consultation in progress or expired has no result
    startedAt: Timestamp
    completedAt: Timestamp | None
    profileName: str
    resultType: ResultType
    dangerNotice: DangerNotice | None
    disclaimer: str
    dataStatus: DataStatus | None
    dataVersion: str | None = None
    remedies: list[Remedy]
    medicines: list[Medicine]
    exclusions: list[Exclusion] = []
    illness: Labelled | None = None                 # ILLNESS and UNCERTAIN
    stillLikely: list[Labelled] | None = None
    confidence: int | None = None                   # 0–100
    reasons: list[str] | None = None
    mentioned: list[str] | None = None              # illnesses, allergies and medicines of the own words, not in the profile
    unexplained: list[str] | None = None            # symptoms this result says nothing about: a second problem?
    noSafeMedicine: bool | None = None
    followUp: str | None = None
    prescriptionMayBeNeeded: bool | None = None
    prescriptionMessage: str | None = None
    uncheckedProfileItems: list[str] | None = None
    weightUncertainUsed: bool | None = None
    message: str | None = None                      # UNCERTAIN and the referrals
    outsideLimits: bool | None = None


class AcknowledgementOut(Out):
    status: Literal["COMPLETED"]


class HistoryItem(Out):
    consultationId: str
    startedAt: Timestamp
    status: Status
    resultType: ResultType | None
    illness: str | None
    dangerLevel: Literal["NONE", "URGENT", "EMERGENCY"]


class HistoryOut(Out):
    items: list[HistoryItem]
    page: int
    pageSize: int
    total: int


# ------------------------------------------------------------------ administration (API-22 – API-25)
class ImportCreatedOut(Out):
    importId: str


class ImportProblem(Out):
    file: str | None
    row: int | None                 # spreadsheet numbering: the header is row 1
    column: str | None
    issue: str


class FileDiff(Out):
    added: int
    changed: int
    removed: int


class ImportReportOut(Out):
    importId: str
    dataVersion: str
    status: Literal["VALID", "INVALID"]
    versionStatus: Literal["IMPORTED", "ACTIVE", "RETIRED", "REJECTED"]
    reviewStatus: str | None
    reviewerName: str | None
    contentHash: str
    errors: list[ImportProblem]
    diffSummary: dict[str, FileDiff]
    importedAt: Timestamp
    activatedAt: Timestamp | None


class ActivationOut(Out):
    dataVersion: str
    activatedAt: Timestamp


class AuditEventOut(Out):
    id: int
    createdAt: Timestamp
    actorType: Literal["USER", "ADMIN", "SYSTEM"] | None
    actorHash: str | None
    action: str
    entityType: str | None
    entityRef: str | None
    summary: dict[str, Any] | str | None   # codes, counts, hashes and versions: no personal data (§8.8)


class AuditLogOut(Out):
    items: list[AuditEventOut]
    page: int
    pageSize: int
    total: int
