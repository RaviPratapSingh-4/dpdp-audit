from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Host = Annotated[str, StringConstraints(max_length=253)]


class ScanRequest(BaseModel):
    url: str = Field(max_length=2048)
    consent_is_basis: bool | None = None
    audience_includes_children: bool | None = None
    ecommerce_ge_2cr_users: bool | None = None
    analyze_policy: bool = False
    first_party: list[Host] = Field(default_factory=list, max_length=10)


class ScanCreated(BaseModel):
    id: str
    status: str


class ScanSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    target_url: str
    status: str
    created_at: datetime
    finished_at: datetime | None = None
    error: str | None = None


class ScanDetail(ScanSummary):
    context: dict
    report: dict | None = None