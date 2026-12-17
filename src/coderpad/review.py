"""Interview review, catalog and Screen campaign contracts."""

from typing import ClassVar, Literal
from urllib.parse import parse_qs, urlsplit

from pydantic import BaseModel, ConfigDict, Field, JsonValue


class _Response(BaseModel):
    """Keep additions to API responses available to callers."""

    model_config: ClassVar[ConfigDict] = ConfigDict(extra="allow", frozen=True)


class ExternalFile(BaseModel):
    """An overlay on a project template."""

    path: str
    contents: str | None = None
    url: str | None = None
    delete: bool | None = None
    hidden: bool | None = None


class Instruction(BaseModel):
    """One step of the external question."""

    instructions: str
    name: str | None = None
    default_visible: bool | None = None
    files: list[str] | None = None


class ExternalQuestion(BaseModel):
    """Starter code for a new pad environment."""

    question_id: str
    language: str
    title: str | None = None
    project_template_version: str | None = None
    contents: str | None = None
    file_contents: list[ExternalFile] | None = Field(
        default=None, max_length=400
    )
    candidate_instructions: list[Instruction] | None = None
    solution: str | None = Field(default=None, repr=False)
    custom_database_id: int | None = None
    ai_assist_enabled: bool | None = None


class Artifact(_Response):
    """A short-lived reference to private interview material."""

    name: str
    kind: str
    content_type: str | None = None
    bytes: int | None = None
    sha256: str | None = None
    signed_url: str | None = Field(default=None, repr=False)


class ArtifactIndex(_Response):
    """Generated files for an ended pad or submitted take-home."""

    version: int
    pad: str
    generated_at: str
    artifacts: list[Artifact]


class ContentItem(_Response):
    """Metadata for a question visible to the current user."""

    external_id: str
    title: str
    status: str
    visibility: str
    seen_at: str
    language: str | None = None
    difficulty_level: int | None = None
    has_private_content: bool
    tags: list[JsonValue]


class ContentPage(_Response):
    """A page in change order."""

    items: list[ContentItem]
    library: str
    total: int
    next_page: str | None = None

    @property
    def next_cursor(self) -> str | None:
        """Extract the cursor without following the supplied URL."""
        if self.next_page is None:
            return None
        values = parse_qs(qs=urlsplit(url=self.next_page).query)
        return next(iter(values.get("cursor", [])), None)


class Vocabulary(_Response):
    """Shared catalog terms."""

    languages: list[str]
    tags: list[JsonValue]
    project_templates: list[JsonValue]
    difficulties: list[JsonValue]
    modalities: list[JsonValue]
    links: dict[str, JsonValue]


class Feedback(_Response):
    """One issue reported inside a pad."""

    id: int
    category: str
    created_at: str
    pad_id: str | None = None
    text: str | None = None
    user_email: str | None = None


class FeedbackPage(_Response):
    """Organization feedback with page links."""

    pad_feedbacks: list[Feedback]
    total: int
    next_page: str | None = None
    prev_page: str | None = None


class Condition(_Response):
    """A campaign score threshold."""

    operator: Literal["GTE", "LT", "EQUALS"]
    type: Literal["POINT_SCORE", "COMPARATIVE_SCORE"]
    value: int


class Action(_Response):
    """An approval decision or tags to apply."""

    type: Literal["UPDATE_APPROVAL_STATUS", "ADD_TAGS"]
    tags: list[str] | None = None
    value: Literal["PASSED", "REJECTED", "TO_REVIEW"] | None = None


class Rule(_Response):
    """Actions to take when all conditions hold."""

    enabled: bool | None = None
    conditions: list[Condition] | None = None
    actions: list[Action] | None = None


class Automation(_Response):
    """Complete campaign automation configuration."""

    enabled: bool
    rules: list[Rule] | None = None


class CampaignInsights(_Response):
    """Statistics for one campaign."""

    id: int | None = None
    invitations: dict[str, JsonValue] | None = None
    candidates: dict[str, JsonValue] | None = None
    scores: dict[str, JsonValue] | None = None
    time_spent_seconds: dict[str, JsonValue] | None = None
    candidate_feedback_ratings: dict[str, JsonValue] | None = None


class PlaybackEvent(_Response):
    """An ordered event with its type-specific payload."""

    type: str
    relative_time_ms: int | None = None
    data: JsonValue = None


class Playback(_Response):
    """Playback events in server order."""

    events: list[PlaybackEvent] = Field(default_factory=list[PlaybackEvent])
