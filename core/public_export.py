"""공개 화면·외부 서비스(자소서랍·Study Deck 등) 연동용 공개 공고 데이터 투영.

- config/source-registry.json 의 `public_web: true` 소스만 통과시킨다(약관상 공개 재배포 허용 소스).
- 공개 필드 화이트리스트만 남긴다:
  source, job_id, company, title, category, region, exp_tier, skills, deadline_now,
  deadline_type, url, first_seen, last_seen
- 원본 data/jobs_live.json 은 그대로 두며(비공개 수집기·local/match 는 전체 소스를 사용),
  공개 노출용 사본이 필요할 때만 이 모듈로 투영한다.

사용 예:
    python -m core.public_export --in data/jobs_live.json --out data/jobs_public.json
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

KST = timezone(timedelta(hours=9))
ROOT = Path(__file__).resolve().parent.parent
REGISTRY_PATH = ROOT / "config" / "source-registry.json"

PUBLIC_FIELDS = (
    "source",
    "job_id",
    "company",
    "title",
    "category",
    "region",
    "exp_tier",
    "skills",
    "deadline_now",
    "deadline_type",
    "url",
    "first_seen",
    "last_seen",
)


def load_public_sources(registry_path: Path | str = REGISTRY_PATH) -> set[str]:
    """source-registry.json 에서 public_web=true 인 소스 id 집합."""
    data = json.loads(Path(registry_path).read_text(encoding="utf-8"))
    return {
        str(s.get("id"))
        for s in data.get("sources", [])
        if isinstance(s, dict) and s.get("public_web") is True
    }


def to_public_job(item: dict) -> dict | None:
    """원본 공고 1건을 공개 필드만 남긴 dict 로 투영한다."""
    url = item.get("url")
    if not isinstance(url, str) or not url.startswith(("http://", "https://")):
        return None
    skills = [s for s in (item.get("skills") or []) if isinstance(s, str) and s]
    # 중복 제거(순서 유지)
    skills = list(dict.fromkeys(skills))
    category = item.get("category")
    if category == "미분류":
        category = ""
    deadline_type = item.get("deadline_type")
    if deadline_type not in ("FIXED", "ROLLING"):
        deadline_type = "UNKNOWN"
    return {
        "source": item.get("source"),
        "job_id": item.get("job_id"),
        "company": item.get("company") or "",
        "title": item.get("title") or "",
        "category": category or "",
        "region": item.get("region") or "미기재",
        "exp_tier": item.get("exp_tier") or "미기재",
        "skills": skills,
        "deadline_now": item.get("deadline_now") if deadline_type == "FIXED" else None,
        "deadline_type": deadline_type,
        "url": url,
        "first_seen": item.get("first_seen"),
        "last_seen": item.get("last_seen"),
    }


def build_public_payload(data: dict, public_sources: set[str]) -> dict:
    """jobs_live.json 전체 payload 에서 공개 소스만 투영한 payload 를 만든다."""
    items = []
    for item in data.get("items", []):
        if not isinstance(item, dict):
            continue
        if item.get("source") not in public_sources:
            continue
        view = to_public_job(item)
        if view is not None:
            items.append(view)
    return {
        "schema_version": "1",
        "kind": "public_jobs",
        "profile": "public-web",
        "generated_from": data.get("as_of") or data.get("generated_at"),
        "source_as_of": data.get("as_of") or data.get("generated_at"),
        "exported_at": datetime.now(KST).isoformat(timespec="seconds"),
        "public_sources": sorted(public_sources),
        "item_count": len(items),
        "items": items,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="공개 공고 데이터(jobs_public.json) 투영")
    ap.add_argument("--in", dest="src", default=str(ROOT / "data" / "jobs_live.json"))
    ap.add_argument("--out", dest="dst", default=None)
    ap.add_argument("--registry", dest="registry", default=str(REGISTRY_PATH))
    args = ap.parse_args(argv)

    data = json.loads(Path(args.src).read_text(encoding="utf-8"))
    public_sources = load_public_sources(args.registry)
    payload = build_public_payload(data, public_sources)
    text = json.dumps(payload, ensure_ascii=False, indent=1)
    if args.dst:
        Path(args.dst).write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.dst}: {payload['item_count']} items from {sorted(public_sources)}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
