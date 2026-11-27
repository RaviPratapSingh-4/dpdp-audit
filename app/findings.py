from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field

DISCLAIMER = ("Automated, evidence-based readiness signals gathered from one network vantage point. "
              "Not legal advice and not a compliance certification.")


class Status(str, Enum):
    VERIFIED = "verified_observation"
    POTENTIAL = "potential_issue"
    ASSUMPTION = "assumption"
    MANUAL = "manual_verification"


class Severity(str, Enum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Confidence(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class EvidenceRef(BaseModel):
    kind: str
    ref: str
    detail: str = ""


class Finding(BaseModel):
    requirement_id: str
    title: str
    status: Status
    severity: Severity
    confidence: Confidence
    summary: str
    evidence: list[EvidenceRef] = Field(default_factory=list)
    legal_refs: list[str] = Field(default_factory=list)
    recommendation: str = ""
    limitations: str = ""


class ScanContext(BaseModel):
    consent_is_basis: bool | None = None
    audience_includes_children: bool | None = None
    ecommerce_ge_2cr_users: bool | None = None


class Report(BaseModel):
    scan_id: str
    target_url: str
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    context: ScanContext
    findings: list[Finding]
    not_evaluated: list[str]
    disclaimer: str = DISCLAIMER