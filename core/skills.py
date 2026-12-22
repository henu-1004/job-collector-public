"""스킬 태그 사전(config/skills.json) 로딩과 키워드 추출."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

DEFAULT_SKILLS_PATH = Path(__file__).resolve().parent.parent / "config" / "skills.json"

# 영숫자 경계만 본다. 한글은 경계 밖으로 두어 "자바개발" 같은 붙임도 잡는다.
_LEFT = r"(?<![a-z0-9])"
_RIGHT = r"(?![a-z0-9])"


def load_skill_tags(path: str | Path = DEFAULT_SKILLS_PATH) -> list[dict[str, Any]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data["tags"]


def compile_matchers(tags: list[dict[str, Any]]) -> list[tuple[str, str, re.Pattern[str]]]:
    matchers: list[tuple[str, str, re.Pattern[str]]] = []
    for tag in tags:
        aliases = sorted({a.strip().lower() for a in tag.get("aliases", []) if a.strip()}, key=len, reverse=True)
        if not aliases:
            continue
        alt = "|".join(re.escape(a) for a in aliases)
        matchers.append((tag["id"], tag["label"], re.compile(_LEFT + "(?:" + alt + ")" + _RIGHT, re.I)))
    return matchers


def extract_skills(text: str | None, matchers: list[tuple[str, str, re.Pattern[str]]]) -> list[str]:
    """텍스트에서 사전에 정의된 스킬 id 를 사전 순서대로 뽑는다(중복 제거)."""
    if not text:
        return []
    low = text.lower()
    found: list[str] = []
    seen: set[str] = set()
    for tag_id, _label, rx in matchers:
        if tag_id in seen:
            continue
        if rx.search(low):
            seen.add(tag_id)
            found.append(tag_id)
    return found


def label_map(tags: list[dict[str, Any]]) -> dict[str, str]:
    return {t["id"]: t.get("label", t["id"]) for t in tags}
