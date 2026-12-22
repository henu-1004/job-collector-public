"""마이다스 인재경영(Recruiter) 공개 채용 목록 어댑터.

- 대상: config/seeds.json 의 midas 시드(회사별 `<회사>.recruiter.co.kr`).
- 방식: `POST https://api-recruiter.recruiter.co.kr/position/v1/jobflex`
  헤더 `prefix: <회사>.recruiter.co.kr`, 본문 `{"pageableRq":{"page":1,"size":50},
  "filter":{"openStatusList":["OPEN"]}}` → JSON. 키가 필요 없는 공개 목록 API 로 확인됐다.
- robots: 예시 서브도메인 `Allow: /` (첨부·리소스 제외) 확인.
- 상세 페이지는 클라이언트 렌더링이라 추가 호출하지 않는다. 스킬은 제목·태그에서만 추출한다.
"""

from __future__ import annotations

from typing import Any

from core.http import HttpClient
from core.models import RawJob

from .base import PublicAdapter, SourceResult

SOURCE = "midas-recruiter"
API_URL = "https://api-recruiter.recruiter.co.kr/position/v1/jobflex"

CAREER_MAP = {
    "NEW": "신입",
    "NEW_CAREER": "신입·경력",
    "CAREER": "경력",
    "INTERN": "인턴",
}


def _parse_item(item: dict[str, Any], seed: dict[str, Any], host: str) -> RawJob | None:
    sn = item.get("positionSn")
    title = (item.get("title") or "").strip()
    if not sn or not title:
        return None
    sub = host.split(".")[0]
    career = (item.get("careerType") or "").upper()
    exp_hint = CAREER_MAP.get(career)
    tags = [
        (t.get("tagName") or "").strip()
        for t in (item.get("tagList") or [])
        if isinstance(t, dict) and t.get("tagName")
    ]
    end_at = item.get("endDateTime")
    return RawJob(
        source=SOURCE,
        source_job_id=f"midas:{sub}:{sn}",
        company=seed.get("name") or sub,
        title=title,
        url=f"https://{host}/career/jobs/{sn}",
        deadline_raw=end_at,
        deadline_kind="fixed" if end_at else "rolling",
        exp_hint=exp_hint,
        group=seed.get("category", ""),
        employment_type="미기재",
        stack_raw=", ".join(tags),
        text_for_skills=", ".join(tags),
        extra={
            "job_id": f"midas-{sub}-{sn}",
            "seed": host,
            "position_sn": sn,
            "open_status": item.get("openStatus"),
        },
    )


class MidasAdapter(PublicAdapter):
    source = SOURCE

    def __init__(self, *, seeds: list[dict[str, Any]], http: HttpClient, max_pages: int = 2, log=print):
        self.seeds = seeds
        self.http = http
        self.max_pages = max_pages
        self.log = log

    def collect(self) -> SourceResult:
        result = SourceResult(source=SOURCE)
        for seed in self.seeds:
            host = seed["host"]
            try:
                page = 1
                pages = 1
                while page <= pages and page <= self.max_pages:
                    body = {
                        "pageableRq": {"page": page, "size": 50},
                        "filter": {"openStatusList": ["OPEN"]},
                    }
                    data = self.http.post_json(API_URL, body, headers={"prefix": host})
                    data = data or {}
                    items = data.get("list") or []
                    if page == 1:
                        result.units_ok += 1
                        pagination = data.get("pagination") or {}
                        total_pages = int(pagination.get("totalPages") or 1)
                        pages = max(1, min(total_pages, self.max_pages))
                    for item in items:
                        raw = _parse_item(item, seed, host)
                        if raw:
                            result.fetched += 1
                            result.raw_jobs.append(raw)
                    page += 1
            except Exception as e:  # noqa: BLE001
                result.units_failed += 1
                result.failed_seeds.add(host)
                result.errors.append(f"{host}: {type(e).__name__}: {str(e)[:120]}")
        if result.units_ok == 0:
            result.status = "FAILED"
        elif result.fetched == 0:
            result.status = "DEGRADED"
        elif result.units_failed > 0:
            result.status = "PARTIAL"
        else:
            result.status = "SUCCESS"
        return result
