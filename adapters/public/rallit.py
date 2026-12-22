"""랠릿(Rallit) 공개 목록 JSON 어댑터 — 메타데이터 + 원문 링크아웃만.

- 목록: `GET https://www.rallit.com/api/v1/position?pageNumber=1&pageSize=20&keyword=...`
- 상세: `GET https://www.rallit.com/api/v1/position/{id}` — 스킬 추출에만 쓰고 본문은 저장하지 않는다.
- robots: `User-agent: * Allow: /` (지원·인증·마이페이지 등만 차단).
- 약관 주의: 랠릿 약관은 정보의 복사·복제·타인 제공을 금지한다. 그래서 이 어댑터는
  저속(호스트당 1초 간격)·1일 1회·메타데이터(제목·회사·지역·레벨·마감·스킬 태그)와
  원문 링크만 산출물에 남긴다. 상세 본문·설명은 출력에 넣지 않는다.
  대외 공개 덤프·재배포 용도가 아니라 개인 구직 확인용으로만 쓴다.
"""

from __future__ import annotations

import urllib.parse
from typing import Any

from core.http import HttpClient
from core.models import RawJob

from .base import PublicAdapter, SourceResult

SOURCE = "rallit"
LIST_URL = "https://www.rallit.com/api/v1/position"
DETAIL_URL = "https://www.rallit.com/api/v1/position/{id}"

REGION_MAP = {
    "SEOUL": "서울",
    "GANGNAM": "서울",
    "JONGNO": "서울",
    "MAPO": "서울",
    "PANGYO": "경기",
    "GYEONGGI": "경기",
    "BUSAN": "부산",
    "DAEJEON": "대전",
    "DAEGU": "대구",
    "INCHEON": "인천",
    "GWANGJU": "광주",
    "REMOTE": "재택",
    "ETC": "",
}
LEVEL_RANK = {"BEGINNER": 0, "JUNIOR": 1, "MIDDLE": 2, "SENIOR": 3, "IRRELEVANT": 4}


def _exp_hint(levels: list[str] | None) -> str | None:
    lv = [x for x in (levels or []) if x in LEVEL_RANK]
    if not lv:
        return None
    low = min(lv, key=lambda x: LEVEL_RANK[x])
    if low == "BEGINNER":
        return "신입"
    if low == "JUNIOR":
        return "1~3년"
    if low in ("MIDDLE", "SENIOR"):
        return "경력"
    return None


def _parse_item(item: dict[str, Any]) -> RawJob | None:
    pid = item.get("id")
    title = (item.get("title") or "").strip()
    if not pid or not title:
        return None
    levels = item.get("jobLevels") or []
    ended = item.get("endedAt")
    rolling = (not ended) or str(ended).startswith("9999")
    region_code = str(item.get("addressRegion") or "").upper()
    skills = [k for k in (item.get("jobSkillKeywords") or []) if isinstance(k, str)]
    return RawJob(
        source=SOURCE,
        source_job_id=f"rallit:{pid}",
        company=item.get("companyName") or "",
        title=title,
        url=item.get("url") or f"https://www.rallit.com/positions/{pid}",
        deadline_raw=None if rolling else ended,
        deadline_kind="rolling" if rolling else "fixed",
        region_raw=REGION_MAP.get(region_code) or None,
        exp_hint=_exp_hint(levels),
        group="",
        employment_type="미기재",
        stack_raw=", ".join(skills),
        text_for_skills=", ".join(skills),
        extra={
            "job_id": f"rallit-{pid}",
            "partner_type": item.get("partnerType"),
            "job_levels": levels,
        },
    )


def _is_entry_like(item: dict[str, Any]) -> bool:
    levels = item.get("jobLevels") or []
    if any(lv in ("BEGINNER", "JUNIOR") for lv in levels):
        return True
    title = item.get("title") or ""
    return any(tok in title for tok in ("신입", "주니어", "경력무관", "경력 무관", "인턴", "Junior", "Entry"))


class RallitAdapter(PublicAdapter):
    source = SOURCE

    def __init__(
        self,
        *,
        http: HttpClient,
        keywords: list[str] | None = None,
        pages_by_keyword: dict[str, int] | None = None,
        page_size: int = 20,
        max_detail: int = 18,
        log=print,
    ):
        self.http = http
        self.keywords = keywords or ["백엔드", "Java", "Spring"]
        self.pages_by_keyword = pages_by_keyword or {"백엔드": 4, "Java": 2, "Spring": 1}
        self.page_size = page_size
        self.max_detail = max_detail
        self.log = log

    def collect(self) -> SourceResult:
        result = SourceResult(source=SOURCE)
        seen: dict[int, dict[str, Any]] = {}
        request_ok = False
        for kw in self.keywords:
            max_pages = self.pages_by_keyword.get(kw, 1)
            for page in range(1, max_pages + 1):
                try:
                    qs = urllib.parse.urlencode({"pageNumber": page, "pageSize": self.page_size, "keyword": kw})
                    data = self.http.get_json(f"{LIST_URL}?{qs}")
                    request_ok = True
                    payload = data.get("data") or {}
                    items = payload.get("items") or []
                    for item in items:
                        pid = item.get("id")
                        if pid is not None and pid not in seen:
                            seen[pid] = item
                    if not items or page >= int(payload.get("totalPage") or 1):
                        break
                except Exception as e:  # noqa: BLE001
                    result.units_failed += 1
                    result.errors.append(f"list kw={kw} p={page}: {type(e).__name__}: {str(e)[:100]}")
                    break
        if request_ok:
            result.units_ok = 1

        entries: list[dict[str, Any]] = []
        for item in seen.values():
            raw = _parse_item(item)
            if not raw:
                continue
            result.fetched += 1
            result.raw_jobs.append(raw)
            if _is_entry_like(item):
                entries.append(item)

        # 상세 보강: 신입/주니어 후보 중 제목에 Java·Spring·백엔드가 강한 순
        def score(it: dict[str, Any]) -> int:
            t = (it.get("title") or "").lower()
            s = 0
            if "신입" in t or "entry" in t or "junior" in t or "주니어" in t:
                s -= 4
            if "java" in t:
                s -= 3
            if "spring" in t:
                s -= 3
            if "백엔드" in t or "backend" in t:
                s -= 2
            if "BEGINNER" in (it.get("jobLevels") or []):
                s -= 2
            return s

        by_source_id = {raw.source_job_id: raw for raw in result.raw_jobs}
        done = 0
        for item in sorted(entries, key=score):
            if done >= self.max_detail:
                break
            raw = by_source_id.get(f"rallit:{item.get('id')}")
            if not raw:
                continue
            try:
                d = self.http.get_json(DETAIL_URL.format(id=item.get("id")))
                detail = d.get("data") or {}
                kws = [k for k in (detail.get("jobSkillKeywords") or []) if isinstance(k, str)]
                jobs = [j.get("name") for j in (detail.get("jobs") or []) if isinstance(j, dict) and j.get("name")]
                text_parts = [detail.get("content") or "", detail.get("basicQualifications") or "", detail.get("preferredQualifications") or ""]
                from core.textutil import strip_html

                plain = "\n".join(strip_html(p) for p in text_parts if p)
                raw.stack_raw = ", ".join(dict.fromkeys([*kws, *jobs]))
                raw.text_for_skills = plain[:4000]
                if detail.get("companyName"):
                    raw.company = detail["companyName"]
                reg = detail.get("addressRegion")
                addr_main = detail.get("addressMain")
                if addr_main:
                    raw.region_raw = addr_main
                elif isinstance(reg, dict):
                    raw.region_raw = REGION_MAP.get(str(reg.get("code") or "").upper()) or reg.get("name")
                done += 1
            except Exception as e:  # noqa: BLE001
                result.errors.append(f"detail {item.get('id')}: {type(e).__name__}: {str(e)[:80]}")

        if result.units_ok == 0:
            result.status = "FAILED"
        elif result.fetched == 0:
            result.status = "DEGRADED"
        elif result.units_failed > 0:
            result.status = "PARTIAL"
        else:
            result.status = "SUCCESS"
        return result
