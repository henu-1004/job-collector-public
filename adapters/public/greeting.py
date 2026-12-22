"""그리팅(Greeting) 공개 채용 페이지 어댑터.

- 대상: config/seeds.json 의 greeting 시드(회사별 `<회사>.career.greetinghr.com`).
- 경로: `/ko/home` SSR HTML 의 __NEXT_DATA__ 안 `['openings']` 쿼리.
- robots: 확인한 서브도메인 모두 `User-agent: * Allow: /` (지원 페이지 `/o/*/apply` 만 제외).
- 상세: 개발 직무 후보에 한해 `/ko/o/{openingId}` 의 `getOpeningById` → `openingsInfo.detail`
  평문에서 스킬을 보강한다(실행당 예산 제한).
"""

from __future__ import annotations

import re
from typing import Any

from core.models import RawJob
from core.normalize import classify_category, is_dev_category, normalize_region
from core.skills import extract_skills
from core.textutil import next_data, strip_html
from core.http import HttpClient

from .base import PublicAdapter, SourceResult

SOURCE = "greeting-ats"
BASE_DOMAIN = "career.greetinghr.com"


def _find_openings(data: dict[str, Any]) -> list[dict[str, Any]]:
    queries = (
        data.get("props", {}).get("pageProps", {}).get("dehydratedState", {}).get("queries", [])
    )
    for q in queries:
        key = q.get("queryKey") or []
        if key == ["openings"] or (key and key[0] == "openings"):
            payload = q.get("state", {}).get("data")
            if isinstance(payload, list):
                return payload
    return []


def _workspace_name(data: dict[str, Any]) -> str | None:
    try:
        return data["props"]["pageProps"]["careerBaseInfo"]["workspace"]["name"]
    except (KeyError, TypeError):
        return None


def _parse_opening(op: dict[str, Any], seed: dict[str, Any], host: str, workspace: str | None) -> RawJob | None:
    opening_id = op.get("openingId")
    title = (op.get("title") or "").strip()
    if not opening_id or not title:
        return None
    positions = (
        ((op.get("openingJobPosition") or {}).get("openingJobPositions")) or []
    )
    careers: list[str] = []
    places: list[str] = []
    employments: list[str] = []
    fields: list[str] = []
    for p in positions:
        c = (p.get("jobPositionCareer") or {}).get("careerType")
        if c:
            careers.append(c)
        place = p.get("workspacePlace") or {}
        if place.get("workFromHome"):
            places.append("재택")
        elif place.get("place"):
            places.append(place["place"])
        e = (p.get("jobPositionEmployment") or {}).get("employmentType")
        if e:
            employments.append(e)
        wf = (p.get("workspaceField") or {}).get("field")
        occ = (p.get("workspaceOccupation") or {}).get("occupation")
        job = (p.get("workspaceJob") or {}).get("job")
        fields.extend(x for x in (wf, occ, job) if x)

    # 경력 힌트: 구조화 값 우선
    exp_hint: str | None = None
    if "NEW_COMER" in careers:
        exp_hint = "신입"
    elif "NOT_MATTER" in careers:
        exp_hint = "신입·경력"
    elif "EXPERIENCED" in careers:
        exp_hint = "경력"

    emp_map = {
        "FULL_TIME_WORKER": "정규직",
        "CONTRACT_WORKER": "계약직",
        "INTERN_WORKER": "인턴",
        "PART_TIME_WORKER": "파트타임",
    }
    employment = emp_map.get(employments[0], employments[0]) if employments else "미기재"
    sub = host.split(".")[0]
    company = workspace or seed.get("name") or sub
    region_raw = places[0] if places else None
    raw = RawJob(
        source=SOURCE,
        source_job_id=f"greeting:{sub}:{opening_id}",
        company=company,
        title=title,
        url=f"https://{host}/ko/o/{opening_id}",
        deadline_raw=op.get("dueDate"),
        deadline_kind="rolling" if not op.get("dueDate") else "fixed",
        region_raw=region_raw,
        exp_hint=exp_hint,
        group=seed.get("category", ""),
        employment_type=employment,
        stack_raw=", ".join(dict.fromkeys(fields)),
        extra={
            "job_id": f"greeting-{sub}-{opening_id}",
            "seed": host,
            "opening_id": opening_id,
        },
    )
    return raw


def _parse_detail(html: str) -> dict[str, Any]:
    data = next_data(html) or {}
    queries = (
        data.get("props", {}).get("pageProps", {}).get("dehydratedState", {}).get("queries", [])
    )
    out: dict[str, Any] = {}
    for q in queries:
        key = q.get("queryKey") or []
        if "getOpeningById" in key:
            payload = (q.get("state", {}).get("data") or {})
            d = payload.get("data") if isinstance(payload, dict) else None
            if not isinstance(d, dict):
                continue
            info = d.get("openingsInfo") or {}
            out["detail_text"] = strip_html(info.get("detail") or "")
            ci = d.get("careerInfo") or {}
            if ci.get("type") is not None:
                out["career"] = ci
    return out


class GreetingAdapter(PublicAdapter):
    source = SOURCE

    def __init__(self, *, seeds: list[dict[str, Any]], http: HttpClient, matchers, max_detail: int = 25, log=print):
        self.seeds = seeds
        self.http = http
        self.matchers = matchers
        self.max_detail = max_detail
        self.log = log

    def collect(self) -> SourceResult:
        result = SourceResult(source=SOURCE)
        detail_candidates: list[tuple[int, RawJob]] = []
        for seed in self.seeds:
            host = seed["host"]
            try:
                html = self.http.get_text(f"https://{host}/ko/home")
                data = next_data(html)
                if not data:
                    raise ValueError("__NEXT_DATA__ 없음")
                openings = _find_openings(data)
                workspace = _workspace_name(data)
                result.units_ok += 1
                for op in openings:
                    raw = _parse_opening(op, seed, host, workspace)
                    if not raw:
                        continue
                    result.fetched += 1
                    result.raw_jobs.append(raw)
                    cat = classify_category(raw.title)
                    quick_skills = extract_skills(raw.title, self.matchers)
                    if is_dev_category(cat, quick_skills):
                        priority = 0 if cat == "백엔드" else 1
                        detail_candidates.append((priority, raw))
            except Exception as e:  # noqa: BLE001 - 소스별 실패는 기록하고 계속
                result.units_failed += 1
                result.failed_seeds.add(host)
                result.errors.append(f"{host}: {type(e).__name__}: {str(e)[:120]}")
        # 상세 보강(예산 제한, 백엔드 우선)
        detail_candidates.sort(key=lambda x: x[0])
        for _prio, raw in detail_candidates[: self.max_detail]:
            try:
                html = self.http.get_text(raw.url)
                info = _parse_detail(html)
                text = info.get("detail_text") or ""
                if text:
                    raw.text_for_skills = text[:4000]
                if not raw.exp_hint and info.get("career"):
                    ci = info["career"]
                    frm = ci.get("from")
                    if isinstance(frm, int) and frm > 0:
                        raw.exp_hint = "경력"
                    elif frm == 0:
                        raw.exp_hint = "신입"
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
