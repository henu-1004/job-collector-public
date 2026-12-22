"""공개 어댑터 공통 형식."""

from __future__ import annotations

from dataclasses import dataclass, field

from core.models import RawJob


@dataclass
class SourceResult:
    source: str
    status: str = "FAILED"  # SUCCESS | PARTIAL | DEGRADED | FAILED | SKIPPED | NOT_CONFIGURED
    raw_jobs: list[RawJob] = field(default_factory=list)
    fetched: int = 0
    units_ok: int = 0
    units_failed: int = 0
    failed_seeds: set[str] = field(default_factory=set)
    errors: list[str] = field(default_factory=list)
    note: str = ""


class PublicAdapter:
    source: str = ""

    def collect(self) -> SourceResult:  # pragma: no cover - 인터페이스
        raise NotImplementedError
