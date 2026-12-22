"""CI 출력 게이트 — 빈/깨진 결과로 기존 정상본을 덮어쓰지 못하게 막는다."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class GateDecision:
    allowed: bool
    new_count: int
    prev_count: int
    reason: str = ""


def evaluate_gate(new_count: int, prev_count: int, *, min_items: int = 1, max_drop_ratio: float = 0.5) -> GateDecision:
    """새 결과 건수가 0 이하이거나 직전 대비 50% 미만이면 발행을 막는다.

    - prev_count <= 0 (첫 실행) 이면 개수 하한만 본다.
    - 직전 정상본(jobs_live.json)은 그대로 남는다.
    """
    if new_count < min_items:
        return GateDecision(False, new_count, prev_count, f"items={new_count} < min_items={min_items}")
    if prev_count > 0 and new_count < prev_count * max_drop_ratio:
        return GateDecision(
            False,
            new_count,
            prev_count,
            f"item count dropped {new_count}/{prev_count} (< {int(max_drop_ratio * 100)}% of previous run)",
        )
    return GateDecision(True, new_count, prev_count, "ok")
