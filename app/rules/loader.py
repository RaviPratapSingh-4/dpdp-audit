import pathlib
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict

DEFAULT_PATH = pathlib.Path(__file__).parent / "requirements.yaml"


class Requirement(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    title: str
    refs: list[str]
    external_signal: str
    not_observable: str
    default_status: Literal["potential_issue", "manual_verification", "assumption"]
    applies_when: list[str] = []
    note: str = ""


def load_requirements(path=DEFAULT_PATH) -> dict[str, Requirement]:
    data = yaml.safe_load(pathlib.Path(path).read_text(encoding="utf-8"))
    reqs = [Requirement(**r) for r in data["requirements"]]
    ids = [r.id for r in reqs]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate requirement ids")
    return {r.id: r for r in reqs}