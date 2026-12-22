"""예절 있는 HTTP 클라이언트 (표준 라이브러리만 사용).

- 정직한 User-Agent 를 보낸다.
- 호스트당 요청 간격을 지킨다(기본 0.8초, 어댑터별로 조절).
- 5xx/네트워크 오류는 지수 백오프로 재시도한다(기본 2회).
- 프록시 로테이션·CAPTCHA 우회·로그인 자동화는 하지 않는다.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


DEFAULT_UA = (
    "job-collector-public/0.1 "
    "(+https://github.com/henu-1004/job-collector-public)"
)


class HttpError(RuntimeError):
    def __init__(self, status: int, url: str, message: str = ""):
        self.status = status
        self.url = url
        super().__init__(f"HTTP {status} {url} {message}".strip())


class HttpClient:
    """순차 호출 전용. 병렬 순회를 하지 않는다."""

    def __init__(
        self,
        *,
        user_agent: str = DEFAULT_UA,
        timeout: float = 20.0,
        retries: int = 2,
        backoff: float = 2.0,
        delay: float = 0.8,
        sleep=time.sleep,
    ):
        self.user_agent = user_agent
        self.timeout = timeout
        self.retries = retries
        self.backoff = backoff
        self.delay = delay
        self._sleep = sleep
        self._last_request_at: dict[str, float] = {}
        self.request_count = 0

    # -- 내부 ---------------------------------------------------------------
    def _wait_host(self, host: str) -> None:
        last = self._last_request_at.get(host)
        now = time.monotonic()
        if last is not None and self.delay > 0:
            remain = self.delay - (now - last)
            if remain > 0:
                self._sleep(remain)
        self._last_request_at[host] = time.monotonic()

    def request(
        self,
        url: str,
        *,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        body: Any = None,
        timeout: float | None = None,
    ) -> tuple[int, bytes]:
        parsed = urllib.parse.urlparse(url)
        host = parsed.netloc
        hdrs = {"User-Agent": self.user_agent, "Accept": "*/*"}
        if headers:
            hdrs.update(headers)
        data: bytes | None = None
        if body is not None:
            if isinstance(body, (bytes, bytearray)):
                data = bytes(body)
            elif isinstance(body, str):
                data = body.encode("utf-8")
            else:
                data = json.dumps(body, ensure_ascii=False).encode("utf-8")
                hdrs.setdefault("Content-Type", "application/json")
        last_err: Exception | None = None
        for attempt in range(self.retries + 1):
            self._wait_host(host)
            req = urllib.request.Request(
                url, data=data, headers=hdrs, method=method
            )
            try:
                with urllib.request.urlopen(
                    req, timeout=timeout or self.timeout
                ) as resp:
                    self.request_count += 1
                    return resp.status, resp.read()
            except urllib.error.HTTPError as e:  # 4xx/5xx
                self.request_count += 1
                last_err = HttpError(e.code, url, e.reason or "")
                if e.code < 500 and e.code != 429:
                    break
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                last_err = e
            if attempt < self.retries:
                self._sleep(self.backoff * (attempt + 1))
        assert last_err is not None
        raise last_err

    def get_text(self, url: str, *, headers: dict[str, str] | None = None, timeout: float | None = None) -> str:
        _, raw = self.request(url, headers=headers, timeout=timeout)
        return raw.decode("utf-8", errors="replace")

    def get_json(self, url: str, *, headers: dict[str, str] | None = None, timeout: float | None = None) -> Any:
        _, raw = self.request(url, headers=headers, timeout=timeout)
        return json.loads(raw.decode("utf-8", errors="replace"))

    def post_json(
        self,
        url: str,
        body: Any,
        *,
        headers: dict[str, str] | None = None,
        timeout: float | None = None,
    ) -> Any:
        h = {"Content-Type": "application/json", "Accept": "application/json"}
        if headers:
            h.update(headers)
        _, raw = self.request(url, method="POST", headers=h, body=body, timeout=timeout)
        text = raw.decode("utf-8", errors="replace").strip()
        return json.loads(text) if text else None
