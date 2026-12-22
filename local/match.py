"""로컬 개인화 매칭기.

  cp local/profile.example.json local/profile.json   # 본인 값으로 수정
  python -m local.match --jobs data/jobs_live.json --profile local/profile.json \
      --out-html local/report.html --out-json local/report.json

규칙 기반(비AI) 매칭만 한다. 자동 S/A/B 점수·등급은 만들지 않는다.
각 공고마다 보유 스택(matched)·부족 스택(missing)·매칭 사유·노이즈 컷 사유를 계산한다.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SKILLS_PATH = ROOT / "config" / "skills.json"
STUDY_DECK_BASE = "https://henu-1004.github.io/study-deck/"
SOURCE_LABEL = {
    "greeting-ats": "그리팅(기업 채용)",
    "ninehire-ats": "나인하이어(기업 채용)",
    "midas-recruiter": "마이다스 인재경영",
    "rallit": "랠릿",
    "data-go-kr": "공공데이터포털",
}

KST = timezone(timedelta(hours=9))
DECISION_RANK = {"matched": 0, "confirm": 1, "excluded": 2}
DECISION_LABEL = {"matched": "추천 매칭", "confirm": "확인 필요", "excluded": "노이즈 컷"}


# ---------------------------------------------------------------------------
# 작은 도우미
# ---------------------------------------------------------------------------
def _load_skill_tags(path: Path = SKILLS_PATH) -> tuple[list[dict[str, Any]], dict[str, str], dict[str, dict[str, Any]]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    tags = data["tags"]
    labels = {t["id"]: t.get("label", t["id"]) for t in tags}
    by_id = {t["id"]: t for t in tags}
    return tags, labels, by_id


def _compile_alias_rx(alias: str) -> re.Pattern[str]:
    a = alias.strip().lower()
    if re.fullmatch(r"[a-z0-9+#./\- ]+", a):
        return re.compile(r"(?<![a-z0-9])" + re.escape(a) + r"(?![a-z0-9])", re.I)
    return re.compile(re.escape(a), re.I)


def _text_has(text: str, keyword: str) -> bool:
    if not keyword:
        return False
    return _compile_alias_rx(keyword).search(text) is not None


def _skills_from_text(text: str, tags: list[dict[str, Any]]) -> list[str]:
    low = [t for t in tags if any(_compile_alias_rx(a).search(text) for a in t.get("aliases", []))]
    # 사전 순서 유지
    found = {t["id"] for t in low}
    return [t["id"] for t in tags if t["id"] in found]


def job_skills(job: dict[str, Any], tags: list[dict[str, Any]]) -> list[str]:
    """공고의 정규화 스킬 id 목록. skills[] 가 있으면 우선하고, stack·title 에서 빈 곳을 보강."""
    ids: list[str] = []
    for s in job.get("skills") or []:
        if isinstance(s, str) and s not in ids:
            ids.append(s)
    hay = " ".join([job.get("title") or "", job.get("stack") or ""])
    for s in _skills_from_text(hay, tags):
        if s not in ids:
            ids.append(s)
    # 사전 순서로 정렬(리포트 가독성)
    order = {t["id"]: i for i, t in enumerate(tags)}
    return sorted(ids, key=lambda x: order.get(x, 999))


def compute_dday(deadline_now: str | None, deadline_type: str | None, today: date) -> int | None:
    if deadline_type and deadline_type != "FIXED":
        return None
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", str(deadline_now or ""))
    if not m:
        return None
    try:
        d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None
    return (d - today).days


def study_deck_url(skills: list[str], limit: int = 8) -> str:
    ids = [s for s in skills if s][:limit]
    return STUDY_DECK_BASE + "?skills=" + ",".join(ids)


# ---------------------------------------------------------------------------
# 매칭 규칙
# ---------------------------------------------------------------------------
def evaluate_job(job: dict[str, Any], profile: dict[str, Any], tags: list[dict[str, Any]], labels: dict[str, str], today: date) -> dict[str, Any]:
    owned = [s for s in profile.get("owned_skills", []) if isinstance(s, str)]
    learning = [s for s in profile.get("learning_skills", []) if isinstance(s, str)]
    owned_set, learning_set = set(owned), set(learning)

    title = (job.get("title") or "").strip()
    company = (job.get("company") or "").strip()
    stack_txt = job.get("stack") or ""
    region = job.get("region") or "미기재"
    exp_tier = job.get("exp_tier") or "미기재"
    category = job.get("category") or "미분류"
    employment = job.get("employment_type") or "미기재"

    skills = job_skills(job, tags)
    matched = [s for s in skills if s in owned_set]
    learning_hit = [s for s in skills if s in learning_set]
    missing = [s for s in skills if s not in owned_set and s not in learning_set]

    reasons: list[str] = []
    hard: list[str] = []   # 노이즈 컷(제외)
    soft: list[str] = []   # 확인 필요 사유

    # 1) 직무 일치
    role_hits = [r for r in profile.get("target_roles", []) if _text_has(title, r)]
    if role_hits:
        reasons.append("직무 일치: " + ", ".join(dict.fromkeys(role_hits[:3])))
    elif category == "백엔드":
        reasons.append("직무 일치: 백엔드 분류")

    # 2) 스택 커버리지
    if matched:
        reasons.append(f"보유 스택 {len(matched)}/{len(skills)}개 일치: " + ", ".join(labels.get(s, s) for s in matched[:5]))
    if missing:
        soft_missing_note = f"부족 스택 {len(missing)}개: " + ", ".join(labels.get(s, s) for s in missing[:5])

    # 3) 경력 조건
    career = (profile.get("career") or "신입").strip()
    exp_ok = True
    if exp_tier == "신입":
        reasons.append("경력 조건 일치: 신입")
    elif exp_tier == "신입·경력":
        reasons.append("경력 조건 일치: 신입·경력(경력무관)")
    elif exp_tier == "인턴":
        soft.append("인턴 공고")
    elif exp_tier in ("경력", "1~3년"):
        exp_ok = False
        hard.append(f"경력 요구({exp_tier})")
    # 제목의 연수 표기 보강
    m = re.search(r"경력\s*(\d+)\s*년|(\d+)\s*년\s*(?:이상|~|-|이하)", title)
    if m and exp_ok:
        n = int(m.group(1) or m.group(2))
        if n >= 2 and not re.search(r"신입|무관|주니어", title):
            exp_ok = False
            hard.append(f"제목에 경력 {n}년 요구")
        elif n == 1 and "신입" not in title:
            soft.append("경력 1년 이상 표기")

    # 4) 지역
    regs = profile.get("regions") or {}
    preferred = regs.get("preferred") or []
    acceptable = regs.get("acceptable") or []
    if region == "재택" and regs.get("remote_ok", True):
        reasons.append("지역: 재택 가능")
    elif region in preferred:
        reasons.append(f"지역 우선: {region}")
    elif region in acceptable:
        reasons.append(f"지역 허용: {region}")
    elif region and region not in ("미기재",):
        soft.append(f"지역 비선호: {region}")

    # 5) 도메인 친화도
    hay = " ".join([title, company, stack_txt])
    domain_hits = [d for d in profile.get("preferred_domains", []) if _text_has(hay, d)]
    if domain_hits:
        reasons.append("도메인 일치: " + ", ".join(dict.fromkeys(domain_hits[:3])))

    # 6) 프로젝트 소재
    project_hits: list[dict[str, Any]] = []
    for proj in profile.get("projects", []) or []:
        ps = set(proj.get("skills") or [])
        overlap = [s for s in skills if s in ps]
        dom = [d for d in (proj.get("domains") or []) if _text_has(hay, d)]
        if overlap or dom:
            project_hits.append(
                {
                    "name": proj.get("name", ""),
                    "summary": proj.get("summary", ""),
                    "matched_skills": overlap,
                    "matched_domains": dom,
                    "why": ("스택 " + ", ".join(labels.get(s, s) for s in overlap[:4]) if overlap else "")
                    + (" · " if overlap and dom else "")
                    + ("도메인 " + ", ".join(dom[:2]) if dom else ""),
                }
            )
    project_hits.sort(key=lambda p: -(len(p["matched_skills"]) * 2 + len(p["matched_domains"])))
    project_hits = project_hits[:2]
    if project_hits:
        reasons.append("쓸 프로젝트 소재: " + ", ".join(p["name"] for p in project_hits))

    # 7) 마감
    dday = compute_dday(job.get("deadline_now"), job.get("deadline_type"), today)
    if dday is not None and 0 <= dday <= 3:
        reasons.append("마감 임박: " + ("오늘 마감" if dday == 0 else f"D-{dday}"))

    # 8) 노이즈 컷
    avoid_text = " ".join([title, company, employment])
    for kw in profile.get("avoid_keywords", []):
        if _text_has(avoid_text, kw):
            hard.append(f"기피 키워드: {kw}")
    for kw in profile.get("avoid_company_keywords", []):
        if kw and kw.lower() in company.lower():
            hard.append(f"기피 기업: {kw}")
    for kw in profile.get("avoid_keywords", []):
        if _text_has(stack_txt, kw) and not _text_has(avoid_text, kw):
            soft.append(f"스택에 기피 표현: {kw}")
    if category == "비개발":
        hard.append("비개발 직무")
    if exp_tier == "경력":
        pass  # 이미 hard 에 들어감

    # 직무·스택이 전혀 안 맞는 경우
    if not hard and not role_hits and category != "백엔드" and not matched:
        hard.append("직무·스택 불일치")

    # 인접 직무(프론트/모바일/AI 등)는 매칭 스택이 있을 때만 확인 필요로 남긴다
    if category not in ("백엔드", "풀스택", "미분류") and matched:
        soft.append(f"인접 직무({category})")
    if not matched and not hard:
        soft.append("보유 스택 일치 없음")
    if dday is not None and dday < 0:
        hard.append("마감 지남")

    hard = list(dict.fromkeys(hard))
    soft = list(dict.fromkeys(soft))

    if hard:
        decision = "excluded"
    elif soft:
        decision = "confirm"
    else:
        decision = "matched"

    return {
        "job_id": job.get("job_id"),
        "company": company,
        "title": title,
        "url": job.get("url"),
        "source": SOURCE_LABEL.get(job.get("source"), job.get("source")),
        "deadline": job.get("deadline"),
        "deadline_now": job.get("deadline_now"),
        "deadline_type": job.get("deadline_type") or "UNKNOWN",
        "dday": dday,
        "exp_tier": exp_tier,
        "region": region,
        "category": category,
        "employment_type": employment,
        "skills": skills,
        "matched_skills": matched,
        "missing_skills": missing,
        "learning_skills": learning_hit,
        "reasons": reasons,
        "noise_flags": hard,
        "soft_flags": soft,
        "projects": project_hits,
        "decision": decision,
        "decision_label": DECISION_LABEL[decision],
        "study_url": study_deck_url(missing + learning_hit, limit=8),
    }


def build_report(jobs_payload: dict[str, Any], profile: dict[str, Any], *, jobs_path: str = "", today: date | None = None) -> dict[str, Any]:
    tags, labels, _by_id = _load_skill_tags()
    today = today or datetime.now(KST).date()
    items_raw = jobs_payload.get("items") or []
    evaluated = [evaluate_job(j, profile, tags, labels, today) for j in items_raw]
    evaluated.sort(
        key=lambda r: (
            DECISION_RANK[r["decision"]],
            -len(r["matched_skills"]),
            r["dday"] if r["dday"] is not None and r["dday"] >= 0 else 9999,
            r["company"],
            r["title"],
        )
    )

    matched_cnt = sum(1 for r in evaluated if r["decision"] == "matched")
    confirm_cnt = sum(1 for r in evaluated if r["decision"] == "confirm")
    excluded_cnt = sum(1 for r in evaluated if r["decision"] == "excluded")

    matched_skill_counter: Counter[str] = Counter()
    missing_skill_counter: Counter[str] = Counter()
    for r in evaluated:
        if r["decision"] == "excluded":
            continue
        for s in r["matched_skills"]:
            matched_skill_counter[s] += 1
        for s in r["missing_skills"] + r["learning_skills"]:
            missing_skill_counter[s] += 1

    def with_label(counter: Counter[str], limit: int = 12) -> list[dict[str, Any]]:
        return [
            {"id": sid, "label": labels.get(sid, sid), "count": cnt}
            for sid, cnt in counter.most_common(limit)
        ]

    top_missing = with_label(missing_skill_counter, 10)
    summary = {
        "total": len(evaluated),
        "matched": matched_cnt,
        "confirm": confirm_cnt,
        "excluded": excluded_cnt,
        "top_matched_skills": with_label(matched_skill_counter, 10),
        "top_missing_skills": top_missing,
        "study_url": study_deck_url([x["id"] for x in top_missing], limit=8),
    }
    return {
        "generated_at": datetime.now(KST).replace(microsecond=0).isoformat(),
        "as_of": jobs_payload.get("as_of") or jobs_payload.get("generated_at"),
        "today": today.isoformat(),
        "jobs_file": jobs_path,
        "profile": {
            "name": profile.get("name") or "사용자",
            "headline": profile.get("headline") or "",
            "career": profile.get("career") or "신입",
            "owned_skills": profile.get("owned_skills", []),
            "learning_skills": profile.get("learning_skills", []),
        },
        "summary": summary,
        "items": evaluated,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="수집된 공고와 내 프로필을 대조해 로컬 리포트를 만든다")
    parser.add_argument("--jobs", default=str(ROOT / "data" / "jobs_live.json"), help="jobs_live.json 경로")
    parser.add_argument("--profile", default=str(ROOT / "local" / "profile.json"), help="내 프로필 JSON")
    parser.add_argument("--out-html", default=str(ROOT / "local" / "report.html"))
    parser.add_argument("--out-json", default=str(ROOT / "local" / "report.json"))
    parser.add_argument("--today", default=None, help="YYYY-MM-DD (테스트용 기준일)")
    args = parser.parse_args(argv)

    jobs_path = Path(args.jobs)
    profile_path = Path(args.profile)
    if not jobs_path.exists():
        print(f"수집 결과 파일이 없습니다: {jobs_path}\n먼저 `python -m core.pipeline` 을 실행하세요.", file=sys.stderr)
        return 2
    if not profile_path.exists():
        example = Path(__file__).resolve().parent / "profile.example.json"
        print(
            f"프로필 파일이 없습니다: {profile_path}\n"
            f"예시를 복사해 본인 값으로 고치세요:  cp {example} {profile_path}",
            file=sys.stderr,
        )
        return 2

    jobs_payload = json.loads(jobs_path.read_text(encoding="utf-8"))
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    today = None
    if args.today:
        y, m, d = (int(x) for x in args.today.split("-"))
        today = date(y, m, d)

    report = build_report(jobs_payload, profile, jobs_path=str(jobs_path), today=today)

    out_json = Path(args.out_json)
    out_html = Path(args.out_html)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    from .report import render_html

    out_html.write_text(render_html(report), encoding="utf-8")

    s = report["summary"]
    print(f"[local.match] 공고 {s['total']}건 → 추천 매칭 {s['matched']} · 확인 필요 {s['confirm']} · 노이즈 컷 {s['excluded']}")
    print(f"  HTML: {out_html}")
    print(f"  JSON: {out_json}")
    if s["top_missing_skills"]:
        print("  부족 스택 Top:", ", ".join(f"{x['label']}({x['count']})" for x in s["top_missing_skills"][:5]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
