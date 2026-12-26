"""Request bodies, responses and the extraction contract."""

from datetime import date, datetime
from typing import Annotated, Literal
from zoneinfo import available_timezones

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

SCHEMA_VERSION = "1"
MAX_SOURCE_CHARS = 20_000
MAX_PROPOSALS = 10

SourceKind = Literal["email", "message", "meeting"]
ActionKind = Literal[
    "send_follow_up", "complete_task", "wait_for_response", "reminder", "clarify"
]
OwnerKind = Literal["me", "other", "unknown"]

ALL_TIMEZONES = available_timezones()


def check_timezone(value: str) -> str:
    if value not in ALL_TIMEZONES:
        raise ValueError("Unknown timezone. Use an IANA name such as Asia/Kolkata.")
    return value


Timezone = Annotated[str, AfterValidator(check_timezone)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Label = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")  # a typo in a field name is an error


# ---- Extraction contract: what any provider must return ----


class ExtractedProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title
    action_kind: ActionKind
    owner_kind: OwnerKind
    owner_label: Label | None = None
    due_at: AwareDatetime | None = None
    due_date_local: date | None = None
    clarification: str | None = Field(default=None, max_length=500)
    evidence_quote: str = Field(min_length=3, max_length=2000)
    rationale: str = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def one_kind_of_deadline(self):
        if self.due_at and self.due_date_local:
            raise ValueError("Use due_at or due_date_local, not both")
        return self


class ExtractionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proposals: list[ExtractedProposal] = Field(max_length=MAX_PROPOSALS)


# ---- Sources and proposals over HTTP ----


class SourceCreate(RequestModel):
    kind: SourceKind
    title: Title
    body: str = Field(max_length=MAX_SOURCE_CHARS)
    # Without an offset this is wall-clock time in source_timezone.
    source_occurred_at: datetime
    source_timezone: Timezone

    @model_validator(mode="after")
    def body_has_text(self):
        if not self.body.strip():
            raise ValueError("Paste some text first")
        return self


class AnalysisRun(BaseModel):
    id: str
    provider: str
    status: Literal["running", "succeeded", "failed"]
    error_code: str | None
    error_message: str | None
    rejected_count: int
    created_at: str
    input_tokens: int | None
    output_tokens: int | None


class Proposal(BaseModel):
    id: str
    source_id: str
    source_title: str
    source_kind: SourceKind
    source_occurred_at: str
    timezone: str
    title: str
    action_kind: ActionKind
    owner_kind: OwnerKind
    owner_label: str | None
    due_at: str | None
    due_at_local: str | None  # same instant, as wall-clock time for form inputs
    due_date_local: str | None
    remind_at: str | None
    remind_at_local: str | None
    clarification: str | None
    evidence_quote: str
    rationale: str
    status: Literal["pending", "approved", "dismissed"]
    created_at: str


class ItemPatch(RequestModel):
    """Fields a user may edit. A field left out is unchanged; null clears it."""

    title: Title | None = None
    action_kind: ActionKind | None = None
    owner_kind: OwnerKind | None = None
    owner_label: Label | None = None
    # Without an offset, times are wall-clock time in the source's timezone.
    due_at: datetime | None = None
    due_date_local: date | None = None
    remind_at: datetime | None = None

    @model_validator(mode="after")
    def check(self):
        for field in ("title", "action_kind", "owner_kind", "status"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be empty")
        if self.due_at and self.due_date_local:
            raise ValueError("Use a due time or a due date, not both")
        return self


class ProposalPatch(ItemPatch):
    pass


class ApproveRequest(RequestModel):
    # Must be true to approve something without a clear owner or due date.
    confirm_incomplete: bool = False


TaskStatus = Literal["open", "waiting", "done"]
TaskView = Literal["active", "today", "upcoming", "waiting", "overdue", "completed"]


class TaskPatch(ItemPatch):
    status: TaskStatus | None = None


class Task(BaseModel):
    id: str
    proposal_id: str
    source_id: str
    source_title: str
    evidence_quote: str
    title: str
    action_kind: ActionKind
    owner_kind: OwnerKind
    owner_label: str | None
    status: TaskStatus
    due_at: str | None
    due_at_local: str | None
    due_date_local: str | None
    timezone: str
    remind_at: str | None
    remind_at_local: str | None
    reminder_ack_at: str | None
    created_at: str
    updated_at: str
    completed_at: str | None
    # Worked out from the clock on every read, never stored.
    is_overdue: bool
    is_due_today: bool
    is_reminder_due: bool


class DraftText(BaseModel):
    """What a provider must return for a draft. There is no recipient field on purpose."""

    model_config = ConfigDict(extra="forbid")

    subject: Title
    body: str = Field(min_length=1, max_length=5000)


class DraftPatch(RequestModel):
    subject: Annotated[str, StringConstraints(max_length=200)]
    body: str = Field(max_length=5000)


class Draft(BaseModel):
    id: str
    task_id: str
    subject: str
    body: str
    provider: str
    created_at: str
    updated_at: str


class TaskDetail(Task):
    drafts: list[Draft]  # newest first


class SnoozeRequest(RequestModel):
    # Without an offset this is wall-clock time in the task's timezone.
    remind_at: datetime


class Attention(BaseModel):
    """Each task appears once, in the first group it fits."""

    reminders: list[Task]
    overdue: list[Task]
    today: list[Task]
    waiting: list[Task]
    to_review: list[Proposal]


class WorkspaceSettings(BaseModel):
    timezone: str | None
    now: str
    demo_clock: bool
    local_mode: bool
    provider: str
    provider_is_ai: bool


class SettingsPatch(RequestModel):
    timezone: Timezone


class ClockRequest(RequestModel):
    # null goes back to real time.
    advance_minutes: int | None = Field(ge=1, le=60 * 24 * 31)


class ResetRequest(RequestModel):
    confirm: Literal["ERASE"]


class AssistantRequest(RequestModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1,
                                               max_length=500)]


class AssistantAnswer(BaseModel):
    answer: str
    tool_calls: list[str]  # which read-only tools were used, in order
    from_ai: bool


class Usage(BaseModel):
    model: str | None
    calls_today: int
    daily_limit: int
    total_calls: int
    input_tokens: int
    output_tokens: int
    cost_usd: float  # the SDK's estimate, not a bill


class ResetResult(BaseModel):
    erased: bool


class ActivityItem(BaseModel):
    id: int
    entity_type: str
    entity_id: str | None
    action: str
    created_at: str
    metadata: dict[str, str | int | list[str] | None]
    title: str | None
    can_retry: bool


class Source(BaseModel):
    id: str
    kind: SourceKind
    title: str
    body: str
    source_occurred_at: str
    source_timezone: str
    created_at: str
    latest_run: AnalysisRun | None
    pending_count: int


class SourceDetail(Source):
    proposals: list[Proposal]


class AnalysisResponse(BaseModel):
    run: AnalysisRun
    new_proposals: list[Proposal]
    duplicate_count: int


class DemoSample(BaseModel):
    key: str
    kind: SourceKind
    title: str
    body: str
    source_occurred_at_local: str
    source_timezone: str


class Health(BaseModel):
    status: str
    message: str
    provider: str
    provider_is_ai: bool
    database: str
