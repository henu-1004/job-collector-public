"""정규화된 공고 모델."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class RawJob:
    """어댑터가 돌려주는 원시 공고(정규화 전)."""

    source: str
    source_job_id: str
    company: str
    title: str
    url: str
    deadline_raw: str | None = None
    deadline_kind: str | None = None  # "rolling" | "fixed" | None
    region_raw: str | None = None
    exp_hint: str | None = None
    group: str = ""
    category_hint: str | None = None
    employment_type: str | None = None
    stack_raw: str | None = None
    text_for_skills: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class Job:
    """jobs_live.json items[] 한 건. job-board 기존 필드와 호환된다."""

    job_id: str
    source: str
    source_job_id: str
    company: str
    title: str
    url: str
    deadline: str | None
    deadline_now: str
    deadline_type: str  # FIXED | ROLLING | UNKNOWN
    skills: list[str]
    region: str
    exp_tier: str
    group: str
    category: str
    employment_type: str
    stack: str
    process: str
    first_seen: str
    last_seen: str
    status: str
    content_hash: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        if not d.get("extra"):
            d.pop("extra", None)
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Job":
        known = {f for f in cls.__dataclass_fields__ if f != "extra"}
        data = {k: v for k, v in d.items() if k in known}
        extra = d.get("extra") or {k: v for k, v in d.items() if k not in known}
        data.setdefault("skills", [])
        data.setdefault("extra", extra)
        return cls(**data)
