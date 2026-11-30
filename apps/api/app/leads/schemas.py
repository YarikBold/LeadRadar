from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, Field, model_validator

CRMStatus = Literal[
    "NEW",
    "REVIEW",
    "HIGH_PRIORITY",
    "IN_PROGRESS",
    "CONTACTED",
    "NEGOTIATION",
    "CLIENT",
    "REJECTED",
    "DO_NOT_CONTACT",
]
Priority = Literal["LOW", "NORMAL", "HIGH", "URGENT"]
Verification = Literal[
    "UNCHECKED",
    "SITE_FOUND",
    "NOT_DISCOVERED",
    "NEEDS_REVIEW",
    "MANUAL_NO_SITE",
    "CONFLICT",
]


class RankFilters(BaseModel):
    phone_value: bool = False
    q: str = Field(default="", max_length=150)
    category: list[Annotated[str, Field(max_length=250)]] = Field(
        default_factory=list, max_length=50
    )
    district: str = Field(default="", max_length=100)
    min_score: int = Field(default=0, ge=0, le=100)
    max_score: int = Field(default=100, ge=0, le=100)
    sort: Literal["score_desc", "score_asc", "name", "updated"] = "score_desc"

    @model_validator(mode="after")
    def score_bounds(self):
        if self.min_score > self.max_score:
            raise ValueError("min_score must not exceed max_score")
        return self


class CRMUpdate(BaseModel):
    crm_status: CRMStatus = "NEW"
    priority: Priority = "NORMAL"
    notes: str = Field(default="", max_length=12000)
    favorite: bool = False
    last_contacted_at: AwareDatetime | None = None
    rejection_reason: str | None = Field(default=None, max_length=2000)


class WebsiteReview(BaseModel):
    status: Verification
    reason: str = Field(min_length=1, max_length=2000)


class ReviewDecision(BaseModel):
    reason: str = Field(min_length=1, max_length=2000, pattern=r"\S")
    source_url: str | None = Field(default=None, max_length=2048)


class QualificationDecision(ReviewDecision):
    decision: Literal["COMMERCIAL", "PUBLIC_INSTITUTION", "UNCERTAIN"]


class DomainDecision(ReviewDecision):
    decision: Literal["CHAIN_WEBSITE_REVIEW", "UNVERIFIED", "CONFIRMED", "CLEARED"]

    @model_validator(mode="after")
    def confirm_with_source(self):
        if (
            self.decision in {"CONFIRMED", "CHAIN_WEBSITE_REVIEW"}
            and not self.source_url
        ):
            raise ValueError("A source URL is required for this decision")
        return self
