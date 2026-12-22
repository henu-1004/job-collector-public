"""HTML/JSON 조각을 꺼내는 작은 도우미들."""

from __future__ import annotations

import html as _html
import json
import re
from typing import Any

_NEXT_DATA_RE = re.compile(
    r'<script[^>]*id=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>', re.S | re.I
)
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def next_data(html: str) -> dict[str, Any] | None:
    """Next.js SSR 페이지의 __NEXT_DATA__ JSON 을 꺼낸다. 없으면 None."""
    m = _NEXT_DATA_RE.search(html)
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except json.JSONDecodeError:
        return None


def strip_html(fragment: str | None) -> str:
    """HTML 조각을 공백 정리된 평문으로 바꾼다."""
    if not fragment:
        return ""
    text = re.sub(r"<(br|/p|/div|/li|/tr|/h[1-6])\s*/?>", "\n", fragment, flags=re.I)
    text = _TAG_RE.sub(" ", text)
    text = _html.unescape(text)
    lines = [_WS_RE.sub(" ", ln).strip() for ln in text.splitlines()]
    return "\n".join(ln for ln in lines if ln)


def collapse_ws(text: str | None) -> str:
    return _WS_RE.sub(" ", text or "").strip()
