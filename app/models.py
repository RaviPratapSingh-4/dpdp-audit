from datetime import datetime

from pydantic import BaseModel, Field


class RequestEvidence(BaseModel):
    url: str
    host: str
    registrable_domain: str
    resource_type: str
    third_party: bool
    phase: str = "pre_interaction"
    tracker_category: str = ""


class CookieEvidence(BaseModel):
    name: str
    domain: str
    secure: bool
    http_only: bool
    same_site: str
    expires: float | None = None
    third_party: bool
    phase: str = "pre_interaction"


class FormField(BaseModel):
    name: str
    type: str
    autocomplete: str = ""
    required: bool = False
    checked: bool = False
    label: str = ""


class FormEvidence(BaseModel):
    action: str
    method: str
    fields: list[FormField]
    has_checkbox: bool


class LinkEvidence(BaseModel):
    text: str
    href: str
    kind: str


class PolicyEvidence(BaseModel):
    url: str
    text: str
    sha256: str


class ConsentRun(BaseModel):
    action: str
    banner_found: bool
    accept_first_layer: bool
    reject_first_layer: bool
    accept_label: str = ""
    reject_label: str = ""
    clicked: bool
    pre_click_requests: list[RequestEvidence]
    post_click_requests: list[RequestEvidence]
    cookies: list[CookieEvidence]


class PageSignals(BaseModel):
    https: bool | None = None
    headers: dict[str, str] = Field(default_factory=dict)
    html_lang: str = ""
    hreflang: list[str] = Field(default_factory=list)
    dob_inputs: int = 0
    age_text: bool = False


class ScanEvidence(BaseModel):
    scan_id: str
    target_url: str
    final_url: str
    title: str
    collected_at: datetime
    requests: list[RequestEvidence]
    cookies: list[CookieEvidence]
    forms: list[FormEvidence]
    links: list[LinkEvidence]
    policy: PolicyEvidence | None = None
    notes: list[str] = Field(default_factory=list)
    consent_runs: list[ConsentRun] = Field(default_factory=list)
    signals: PageSignals = Field(default_factory=PageSignals)