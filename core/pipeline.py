"""공개 수집 파이프라인.

  python -m core.pipeline --profile public --out data/jobs_live.json

단계: 수집(adapters/public) → 정규화(core.normalize) → 중복 제거(source+source_job_id)
      → 이전 실행과 병합(first_seen/last_seen, 실패 소스는 직전 정상분 유지)
      → CI 출력 게이트(0건 또는 직전 대비 -50% → 종료코드 1, 기존 파일 유지) → 저장
"""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from .gate import evaluate_gate
from .http import HttpClient
from .models import Job, RawJob
from .normalize import (
    deadline_passed,
    is_dev_category,
    iso_kst,
    normalize_job,
    now_kst,
    today_kst,
)
from .skills import compile_matchers, label_map, load_skill_tags

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = ROOT / "config"
DEFAULT_OUT = ROOT / "data" / "jobs_live.json"

EXP_ORDER = {"신입": 0, "1년미만": 1, "신입·경력": 2, "1~3년": 3, "신입가능(경력성향)": 4, "경력": 5, "인턴": 6, "미기재": 7}


# ---------------------------------------------------------------------------
# 설정·어댑터 생성
# ---------------------------------------------------------------------------
def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def build_adapters(registry: dict[str, Any], seeds: dict[str, Any], http: HttpClient, matchers, only: list[str] | None = None):
    from adapters.public.data_go_kr import DataGoKrAdapter
    from adapters.public.greeting import GreetingAdapter
    from adapters.public.midas import MidasAdapter
    from adapters.public.ninehire import NinehireAdapter
    from adapters.public.rallit import RallitAdapter

    adapters = []
    for src in registry.get("sources", []):
        if not src.get("enabled"):
            continue
        sid = src["id"]
        if only and sid not in only:
            continue
        target = src.get("adapter", "")
        cls_path, _, cls_name = target.partition(":")
        module = importlib.import_module(cls_path)
        cls = getattr(module, cls_name)
        if cls is GreetingAdapter:
            inst = cls(
                seeds=seeds.get("greeting", []),
                http=http,
                matchers=matchers,
                max_detail=int(src.get("max_detail_fetches_per_run", 25)),
            )
        elif cls is NinehireAdapter:
            inst = cls(
                seeds=[dict(s) for s in seeds.get("ninehire", [])],
                http=http,
                matchers=matchers,
                max_detail=int(src.get("max_detail_fetches_per_run", 20)),
            )
        elif cls is MidasAdapter:
            inst = cls(
                seeds=seeds.get("midas", []),
                http=http,
                max_pages=int(src.get("max_pages_per_company", 2)),
            )
        elif cls is RallitAdapter:
            rcfg = seeds.get("rallit", {})
            inst = cls(
                http=http,
                keywords=rcfg.get("keywords"),
                pages_by_keyword=rcfg.get("pages_by_keyword"),
                page_size=int(rcfg.get("page_size", 20)),
                max_detail=int(rcfg.get("max_detail", src.get("max_detail_fetches_per_run", 18))),
            )
        elif cls is DataGoKrAdapter:
            inst = cls(http=http)
        else:  # pragma: no cover
            inst = cls(http=http)
        adapters.append((src, inst))
    return adapters


# ---------------------------------------------------------------------------
# 이전 산출물 읽기
# ---------------------------------------------------------------------------
def load_previous(path: Path) -> tuple[dict[str, Job], int, dict[str, str | None]]:
    if not path.exists():
        return {}, 0, {}
    try:
        data = load_json(path)
    except Exception:  # noqa: BLE001 - 깨진 파일이면 처음부터
        return {}, 0, {}
    items = data.get("items") or []
    prev: dict[str, Job] = {}
    for it in items:
        try:
            job = Job.from_dict(it)
            prev[job.job_id] = job
        except Exception:  # noqa: BLE001
            continue
    last_success = {
        s.get("source"): s.get("last_success_at") for s in (data.get("source_status") or []) if isinstance(s, dict)
    }
    return prev, len(items), last_success


# ---------------------------------------------------------------------------
# 실행
# ---------------------------------------------------------------------------
def sort_key(job: Job):
    dn = job.deadline_now if job.deadline_type == "FIXED" else "9999-99-99"
    return (
        dn,
        EXP_ORDER.get(job.exp_tier, 9),
        job.source,
        job.job_id,
    )


def run_pipeline(
    *,
    config_dir: Path = DEFAULT_CONFIG,
    out_path: Path = DEFAULT_OUT,
    only: list[str] | None = None,
    all_categories: bool = False,
    dry_run: bool = False,
    today: str | None = None,
    http: HttpClient | None = None,
    log=print,
) -> int:
    registry = load_json(config_dir / "source-registry.json")
    seeds = load_json(config_dir / "seeds.json")
    tags = load_skill_tags(config_dir / "skills.json")
    matchers = compile_matchers(tags)
    labels = label_map(tags)

    now = now_kst()
    today_str = today or today_kst()
    http = http or HttpClient()
    adapters = build_adapters(registry, seeds, http, matchers, only)

    prev_map, prev_total, prev_last_success = load_previous(out_path)
    partial_run = bool(only)
    if partial_run:
        prev_total_for_gate = 0
    else:
        prev_total_for_gate = prev_total

    items_by_id: dict[str, Job] = {}
    source_status: list[dict[str, Any]] = []

    # 수집 실행 순서 = registry 순서
    for src, adapter in adapters:
        sid = src["id"]
        try:
            res = adapter.collect()
        except Exception as e:  # noqa: BLE001 - 어댑터 전체 실패도 기록
            from adapters.public.base import SourceResult

            res = SourceResult(source=sid, status="FAILED", errors=[f"{type(e).__name__}: {str(e)[:160]}"])

        kept = 0
        new = 0
        seen_ids: set[str] = set()
        for raw in res.raw_jobs:
            if raw.source_job_id in seen_ids:
                continue
            seen_ids.add(raw.source_job_id)
            prev_job = prev_map.get(raw.extra.get("job_id") or f"{raw.source}-{raw.source_job_id}")
            job = normalize_job(
                raw,
                today=today_str,
                skill_matchers=matchers,
                skill_labels=labels,
                first_seen=prev_job.first_seen if prev_job else None,
            )
            if not all_categories and not is_dev_category(job.category, job.skills):
                continue
            if deadline_passed(job, today_str):
                continue
            if job.job_id in items_by_id:
                continue
            items_by_id[job.job_id] = job
            kept += 1
            if job.job_id not in prev_map:
                new += 1

        # 실패한 소스(또는 실패한 회사)의 직전 정상분 유지 — "수집 결과에 없다고 즉시 마감 금지"
        carried = 0
        if not partial_run:
            if res.status in ("FAILED", "DEGRADED", "NOT_CONFIGURED", "SKIPPED"):
                carry_pred = lambda j, s=sid: j.source == s  # noqa: E731
            elif res.status == "PARTIAL" and res.failed_seeds:
                failed = set(res.failed_seeds)
                carry_pred = lambda j, s=sid, f=failed: j.source == s and j.extra.get("seed") in f  # noqa: E731
            else:
                carry_pred = None
            if carry_pred is not None:
                for job_id, pj in prev_map.items():
                    if carry_pred(pj) and job_id not in items_by_id and not deadline_passed(pj, today_str):
                        items_by_id[job_id] = pj
                        carried += 1

        ok = res.status in ("SUCCESS", "PARTIAL") and res.fetched > 0
        last_success = iso_kst(now) if ok else prev_last_success.get(sid)
        if partial_run and not ok and sid in prev_last_success:
            last_success = prev_last_success.get(sid)
        err_summary = "; ".join(res.errors[:2])[:300] if res.errors else res.note or None
        if res.status == "DEGRADED" and not res.errors:
            err_summary = "extracted 0 items"
        source_status.append(
            {
                "source": sid,
                "status": res.status,
                "last_success_at": last_success,
                "fetched": res.fetched,
                "kept": kept,
                "new": new,
                "carried": carried,
                "error": err_summary,
            }
        )
        log(
            f"[{sid}] {res.status} fetched={res.fetched} kept={kept} new={new} carried={carried}"
            + (f" errors={len(res.errors)}" if res.errors else "")
        )

    items = sorted(items_by_id.values(), key=sort_key)
    new_total = len(items)

    # 이번 실행에 아예 돌지 않은 소스(레지스트리에서 disabled 등)의 직전 정상분도 유지한다.
    if not partial_run:
        ran_sources = {s["source"] for s in source_status}
        orphan_carried = 0
        for job_id, pj in prev_map.items():
            if pj.source not in ran_sources and job_id not in items_by_id and not deadline_passed(pj, today_str):
                items_by_id[job_id] = pj
                orphan_carried += 1
        if orphan_carried:
            items = sorted(items_by_id.values(), key=sort_key)
            new_total = len(items)
            log(f"carried {orphan_carried} items from sources not run this time")

    decision = evaluate_gate(new_total, prev_total_for_gate)
    if not decision.allowed:
        log(f"GATE BLOCKED: {decision.reason} — 기존 파일을 유지한다(직전 정상분 {prev_total}건).")
        return 1

    payload = {
        "schema_version": "2",
        "profile": "public",
        "generated_at": iso_kst(now),
        "as_of": iso_kst(now),
        "today": today_str,
        "item_count": new_total,
        "previous_item_count": prev_total,
        "source_status": source_status,
        "items": [j.to_dict() for j in items],
    }

    if dry_run:
        log(f"DRY-RUN: {new_total} items (prev {prev_total}) — 저장하지 않음")
        return 0

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(out_path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, out_path)
    log(f"WROTE {out_path} — {new_total} items (prev {prev_total}, new {sum(s['new'] for s in source_status)})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="공개 허용 소스 채용 공고 수집기")
    parser.add_argument("--config-dir", default=str(DEFAULT_CONFIG))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--profile", default="public", choices=["public"])
    parser.add_argument("--only-source", action="append", help="지정한 소스 id 만 실행(로컬 점검용)")
    parser.add_argument("--all-categories", action="store_true", help="개발 직군 필터를 끄고 모든 공고 유지")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--today", default=None, help="YYYY-MM-DD (테스트용 기준일)")
    args = parser.parse_args(argv)
    return run_pipeline(
        config_dir=Path(args.config_dir),
        out_path=Path(args.out),
        only=args.only_source,
        all_categories=args.all_categories,
        dry_run=args.dry_run,
        today=args.today,
    )


if __name__ == "__main__":
    sys.exit(main())
