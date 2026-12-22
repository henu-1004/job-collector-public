"""나인하이어(Ninehire) 공개 채용 페이지 어댑터.

- 대상: config/seeds.json 의 ninehire 시드(회사별 `<회사>.ninehire.site`).
- 경로: 회사 페이지마다 다르다(`/job_posting`, `/recruit`, `/careerboard`). 시드에 저장된 경로를 쓰고,
  404 면 후보 경로를 차례로 시도해 찾는다.
- 목록: SSR HTML 의 __NEXT_DATA__ → pageProps.jobPostingsFallback 의 results[].
- 상세: `/job_posting/{addressKey}` 의 pageProps.jobPosting.content 평문으로 스킬을 보강(예산 제한).
- robots: 확인한 서브도메인 `Allow: /_backend/`, `Disallow: /api/`, `/service/` — 우리가 읽는
  `/job_posting`, `/recruit`, `/careerboard` 는 허용 경로다.
"""

from __future__ import annotations

from typing import Any

from core.http import HttpError, HttpClient
from core.models import RawJob
from core.normalize import classify_category, is_dev_category
from core.skills import extract_skills
from core.textutil import next_data, strip_html

from .base import PublicAdapter, SourceResult

SOURCE = "ninehire-ats"
CANDIDATE_PATHS = ("/job_posting", "/recruit", "/careerboard", "/jobs")


def _fallback_results(data: dict[str, Any]) -> list[dict[str, Any]]:
    pp = data.get("props", {}).get("pageProps", {}) or {}
    fb = pp.get("jobPostingsFallback") or {}
    out: list[dict[str, Any]] = []
    if isinstance(fb, dict):
        for v in fb.values():
            if isinstance(v, dict) and isinstance(v.get("results"), list):
                out.extend(x for x in v["results"] if isinstance(x, dict))
    return out


def _parse_item(item: dict[str, Any], seed: dict[str, Any], host: str) -> RawJob | None:
    recruitment_id = item.get("recruitmentId")
    title = (item.get("title") or item.get("externalTitle") or "").strip()
    if not recruitment_id or not title:
        return None
    address_key = item.get("addressKey") or recruitment_id
    sub = host.split(".")[0]

    career = item.get("career") or {}
    ctype = (career.get("type") or "").lower()
    rng = career.get("range") or {}
    exp_hint: str | None = None
    if ctype == "newcomer":
        exp_hint = "신입"
    elif ctype == "experienced":
        exp_hint = "경력"
    elif ctype == "irrelevant":
        exp_hint = "신입·경력"

    deadline_type = (item.get("deadlineType") or "").lower()
    end_at = item.get("endAt")
    deadline_raw = end_at if end_at else None
    deadline_kind = "rolling" if (not end_at) else "fixed"
    if deadline_type in ("open_ended", "until_filled"):
        deadline_kind = "rolling"
        if not end_at and deadline_type == "until_filled":
            deadline_raw = "채용시 마감"

    locations = item.get("jobLocations") or []
    region_raw = None
    if locations and isinstance(locations[0], dict):
        region_raw = locations[0].get("addressName") or locations[0].get("placeName")

    tags = [t.get("content") for t in (item.get("tags") or []) if isinstance(t, dict) and t.get("content")]
    emp_map = {"full_time": "정규직", "contract": "계약직", "intern": "인턴", "part_time": "파트타임", "freelance": "프리랜서"}
    employment = ", ".join(emp_map.get(x, x) for x in (item.get("employmentType") or [])) or "미기재"

    return RawJob(
        source=SOURCE,
        source_job_id=f"ninehire:{sub}:{recruitment_id}",
        company=seed.get("name") or sub,
        title=title,
        url=f"https://{host}/job_posting/{address_key}",
        deadline_raw=deadline_raw,
        deadline_kind=deadline_kind,
        region_raw=region_raw,
        exp_hint=exp_hint,
        group=seed.get("category", ""),
        employment_type=employment,
        stack_raw=", ".join(tags),
        text_for_skills=", ".join(tags),
        extra={
            "job_id": f"ninehire-{sub}-{address_key}",
            "seed": host,
            "recruitment_id": recruitment_id,
            "career_range": rng or None,
        },
    )


def _parse_detail(html: str) -> tuple[str, str | None]:
    data = next_data(html) or {}
    pp = data.get("props", {}).get("pageProps", {}) or {}
    jp = pp.get("jobPosting") or {}
    content = strip_html(jp.get("content") or "")
    company = None
    rec = pp.get("recruitment") or {}
    if rec.get("companyName"):
        company = rec["companyName"]
    return content, company


class NinehireAdapter(PublicAdapter):
    source = SOURCE

    def __init__(self, *, seeds: list[dict[str, Any]], http: HttpClient, matchers, max_detail: int = 20, log=print):
        self.seeds = seeds
        self.http = http
        self.matchers = matchers
        self.max_detail = max_detail
        self.log = log

    def _fetch_list(self, seed: dict[str, Any], host: str) -> tuple[list[dict[str, Any]], str]:
        paths = [seed["path"]] if seed.get("path") else list(CANDIDATE_PATHS)
        last_err: Exception | None = None
        for path in paths:
            try:
                html = self.http.get_text(f"https://{host}{path}")
            except HttpError as e:
                last_err = e
                continue
            data = next_data(html)
            if not data:
                continue
            results = _fallback_results(data)
            if results or path == paths[-1]:
                seed["resolved_path"] = path
                return results, path
        if last_err:
            raise last_err
        return [], paths[0]

    def collect(self) -> SourceResult:
        result = SourceResult(source=SOURCE)
        detail_candidates: list[tuple[int, RawJob]] = []
        for seed in self.seeds:
            host = seed["host"]
            try:
                results, _path = self._fetch_list(seed, host)
                result.units_ok += 1
                for item in results:
                    raw = _parse_item(item, seed, host)
                    if not raw:
                        continue
                    result.fetched += 1
                    result.raw_jobs.append(raw)
                    cat = classify_category(raw.title)
                    quick = extract_skills(raw.title, self.matchers)
                    if is_dev_category(cat, quick):
                        detail_candidates.append((0 if cat == "백엔드" else 1, raw))
            except Exception as e:  # noqa: BLE001
                result.units_failed += 1
                result.failed_seeds.add(host)
                result.errors.append(f"{host}: {type(e).__name__}: {str(e)[:120]}")
        detail_candidates.sort(key=lambda x: x[0])
        for _p, raw in detail_candidates[: self.max_detail]:
            try:
                html = self.http.get_text(raw.url)
                content, company = _parse_detail(html)
                if content:
                    raw.text_for_skills = content[:4000]
                if company:
                    raw.company = company
            except Exception as e:  # noqa: BLE001
                result.errors.append(f"detail {raw.url}: {type(e).__name__}: {str(e)[:80]}")
        result.status = _status_for(result)
        return result


def _status_for(result: SourceResult) -> str:
    if result.units_ok == 0:
        return "FAILED"
    if result.fetched == 0:
        return "DEGRADED"
    if result.units_failed > 0:
        return "PARTIAL"
    return "SUCCESS"
