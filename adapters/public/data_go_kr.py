"""data.go.kr 공공 채용 API 어댑터 (구조만 준비 — 키 미설정 시 건너뜀).

대상(이용허락 제한 없음·개발계정 자동승인으로 알려진 API 두 곳):
  1) 재정경제부_공공기관 채용정보 조회서비스 (15125273)
     - 목록: https://apis.data.go.kr/1051000/recruitment
  2) 인사혁신처_공공취업정보 조회서비스 (15156780)
     - 목록: https://apis.data.go.kr/1760000/PblJobService

환경변수 `DATA_GO_KR_API_KEY` 가 없으면 네트워크를 호출하지 않고
source_status 에 `NOT_CONFIGURED` 로 남긴다. 키를 넣은 뒤에는 아래 `collect()` 의
응답 파싱부를 실제 응답 필드에 맞춰 검증해야 한다(현재 이 저장소에서는 키가 없어
응답 스키마를 실측하지 못했다 — README 의 '확인 필요' 참고).
"""

from __future__ import annotations

import os
import xml.etree.ElementTree as ET
from typing import Any

from core.http import HttpClient
from core.models import RawJob

from .base import PublicAdapter, SourceResult

SOURCE = "data-go-kr"
MOEF_ENDPOINT = "https://apis.data.go.kr/1051000/recruitment"
MOIS_ENDPOINT = "https://apis.data.go.kr/1760000/PblJobService"


class DataGoKrAdapter(PublicAdapter):
    source = SOURCE

    def __init__(self, *, http: HttpClient, log=print):
        self.http = http
        self.log = log

    def collect(self) -> SourceResult:
        key = os.environ.get("DATA_GO_KR_API_KEY", "").strip()
        if not key:
            return SourceResult(
                source=SOURCE,
                status="NOT_CONFIGURED",
                note="DATA_GO_KR_API_KEY 미설정 — 공공 API 구조만 준비된 상태",
            )
        # 키가 있을 때만 호출한다. 응답 필드 매핑은 실제 키로 한 번 확인한 뒤 확정한다.
        result = SourceResult(source=SOURCE)
        try:
            xml_text = self.http.get_text(
                f"{MOEF_ENDPOINT}?serviceKey={key}&pageNo=1&numOfRows=50&type=json"
            )
            raw_jobs = self._parse_moef(xml_text)
            result.raw_jobs.extend(raw_jobs)
            result.fetched = len(raw_jobs)
            result.units_ok = 1
            result.status = "SUCCESS" if raw_jobs else "DEGRADED"
        except Exception as e:  # noqa: BLE001
            result.status = "FAILED"
            result.errors.append(f"moef: {type(e).__name__}: {str(e)[:120]}")
        return result

    @staticmethod
    def _parse_moef(text: str) -> list[RawJob]:
        """방어적 XML 파서(키 발급 후 실제 스키마로 교체·검증 필요)."""
        jobs: list[RawJob] = []
        try:
            root = ET.fromstring(text)
        except ET.ParseError:
            return jobs
        for item in root.findall(".//item"):
            def get(tag: str) -> str:
                el = item.find(tag)
                return (el.text or "").strip() if el is not None and el.text else ""

            title = get("recrutPbancTtl") or get("title")
            job_id = get("recrutPbancSn") or get("sn")
            if not title or not job_id:
                continue
            jobs.append(
                RawJob(
                    source=SOURCE,
                    source_job_id=f"moef:{job_id}",
                    company=get("instNm") or "공공기관",
                    title=title,
                    url=get("srcUrl") or "https://www.data.go.kr/data/15125273/openapi.do",
                    deadline_raw=get("recrutEndDt") or None,
                    region_raw=get("workRgnNmLst") or None,
                    exp_hint=None,
                    group="공공기관",
                    extra={"job_id": f"datagokr-moef-{job_id}"},
                )
            )
        return jobs
