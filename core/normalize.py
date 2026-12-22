"""공고 정규화 — 마감일·지역·경력·직무 분류·스킬 추출."""

from __future__ import annotations

import hashlib
import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Iterable

from .models import Job, RawJob

KST = timezone(timedelta(hours=9))
_TODAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

SIDO = [
    "서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종",
    "경기", "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주",
]
SIDO_ALIASES = {
    "서울특별시": "서울", "부산광역시": "부산", "대구광역시": "대구", "인천광역시": "인천",
    "광주광역시": "광주", "대전광역시": "대전", "울산광역시": "울산", "세종특별자치시": "세종",
    "경기도": "경기", "강원특별자치도": "강원", "강원도": "강원",
    "충청북도": "충북", "충청남도": "충남", "전북특별자치도": "전북", "전라북도": "전북",
    "전라남도": "전남", "경상북도": "경북", "경상남도": "경남", "제주특별자치도": "제주",
}
CITY_TO_SIDO = {
    "포항": "경북", "구미": "경북", "군산": "전북", "익산": "전북", "여수": "전남",
    "창원": "경남", "김해": "경남", "양산": "경남", "울산": "울산", "천안": "충남",
    "아산": "충남", "청주": "충북", "춘천": "강원", "원주": "강원", "판교": "경기",
    "분당": "경기", "성남": "경기", "수원": "경기", "화성": "경기", "용인": "경기",
    "안양": "경기", "고양": "경기", "파주": "경기", "송도": "인천", "청라": "인천",
    "마곡": "서울", "강남": "서울", "여의도": "서울", "가산": "서울", "판교/분당": "경기",
    "마포": "서울", "서초": "서울", "역삼": "서울", "송파": "서울", "구로": "서울",
    "영등포": "서울", "용산": "서울", "성동": "서울", "광진": "서울", "강서": "서울",
    "동작": "서울", "관악": "서울", "금천": "서울", "노원": "서울", "성북": "서울",
    "서대문": "서울", "은평": "서울", "양천": "서울", "종로": "서울", "동대문": "서울",
    "부천": "경기", "안산": "경기", "시흥": "경기", "평택": "경기", "의정부": "경기",
    "광명": "경기", "하남": "경기", "남양주": "경기", "김포": "경기", "군포": "경기",
}

ROLLING_TOKENS = (
    "상시", "채용시", "채용 시", "수시", "until_filled", "open_ended", "rolling",
    "always", "9999-12-31",
)

# 경력 분류
_RE_INTERN = re.compile(r"인턴|intern(?!ational)", re.I)
_RE_NEW = re.compile(r"신입|entry|new\s*comer|newcomer|new\s*grad|주니어|junior", re.I)
_RE_ANY = re.compile(r"경력\s*무관|경력무관|신입\s*[·/&,]\s*경력|신입\s*및\s*경력|경력\s*무방|무관", re.I)
_RE_CAREER = re.compile(r"경력|experienced|시니어|senior|리드|lead", re.I)
_RE_YEARS = re.compile(r"(\d+)\s*년\s*(?:이상|~|-|이하)?", re.I)

# 직무 분류(순서 중요: 구체적인 것 먼저)
# 1) 강한 개발 신호가 있으면 아래 DEV_CATEGORY_RULES 로, 2) 없고 비개발 역할어가 있으면 비개발,
# 3) 그 외에 제목에 '개발'이 있으면 개발(기타), 4) 나머지는 미분류.
STRONG_DEV_RX = re.compile(
    r"개발자|developer|프로그래머|programmer|백[\s-]?엔드|back[\s-]?end|프론트[\s-]?엔드|front[\s-]?end|풀스택|full[\s-]?stack|"
    r"소프트웨어|software|\bsw\b|s/w|엔지니어|engineer|devops|\bsre\b|\bqa\b|테스트\s*엔지니어|임베디드|embedded|"
    r"머신러닝|딥러닝|machine\s*learning|deep\s*learning|데이터\s*(엔지니어|분석가|사이언티스트)|"
    r"안드로이드\s*(개발|엔지니어)|ios\s*(개발|엔지니어)|\bdba\b|아키텍트|architect|"
    r"클라우드\s*(엔지니어|개발)|시스템\s*(엔지니어|개발)|보안\s*(엔지니어|개발|담당|연구|관제)|"
    r"정보보호\s*(담당|개발|엔지니어)|악성코드|모의해킹|취약점\s*분석|포렌식|\babap\b|"
    r"sw\s*개발|sap\s*개발|개발\s*(담당|직|자|팀)|솔루션\s*개발|응용\s*sw|\bml\s*엔지니어|\bai\s*엔지니어",
    re.I,
)
NON_DEV_RX = re.compile(
    r"영업|마케팅|디자이너|기획|\bpd\b|\bmd\b|노무|변호사|세무|회계|총무|인사|\bhr\b|행정|사무\s*(지원|직|원|담당|업무)|비서|구매|자재|"
    r"생산|품질관리|품질본부|안전|환경|약사|간호|영양|의사|투자|경영지원|제휴|컨텐츠|콘텐츠|방송|"
    r"라이브커머스|고객지원|상담|텔러|행원|은행원|사업개발|전략|홍보|\bpr\b|법무|감사|리스크|"
    r"컴플라이언스|\baml\b|상품개발|상품기획|물류\s*관리|배송|매장|점포|조리|미화|경비|운전|텔레마케팅|리서치|번역",
    re.I,
)
CATEGORY_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("풀스택", re.compile(r"풀스택|full[\s-]?stack", re.I)),
    ("프론트엔드", re.compile(r"프론트[\s-]?엔드|front[\s-]?end|퍼블리싱|웹\s*퍼블|react|vue|next\.js", re.I)),
    ("모바일", re.compile(r"안드로이드\s*(개발|엔지니어)|android\s*(developer|engineer)|\bios\s*(개발|엔지니어|developer)|모바일\s*개발|react\s*native|flutter", re.I)),
    ("백엔드", re.compile(r"백[\s-]?엔드|back[\s-]?end|서버\s*개발|서버\s*엔지니어|server\s*(developer|engineer)|api\s*개발|spring|java|jpa|was\s*운영|db\s*개발", re.I)),
    ("AI/ML", re.compile(r"\bai\b|인공지능|머신러닝|딥러닝|machine\s*learning|deep\s*learning|\bml\b|llm|computer\s*vision|비전\s*개발|데이터\s*사이언", re.I)),
    ("데이터", re.compile(r"빅데이터|데이터\s*엔지니어|데이터\s*분석|데이터\s*개발|\bdba\b|data\s*(engineer|analyst|scientist)|etl|dw\s*개발|데이터\s*파이프라인", re.I)),
    ("보안", re.compile(r"보안\s*(엔지니어|개발|담당|연구|관제|솔루션\s*개발)|security|정보보호\s*(담당|개발|엔지니어)|침해|취약점|악성코드|모의해킹|포렌식", re.I)),
    ("QA", re.compile(r"\bqa\b|품질\s*엔지니어|테스트\s*엔지니어|test\s*engineer|test\s*automation|자동화\s*테스트", re.I)),
    ("인프라/DevOps", re.compile(r"devops|\bsre\b|클라우드\s*(엔지니어|개발|운영)|인프라\s*(엔지니어|담당|운영)|시스템\s*엔지니어|네트워크\s*엔지니어|서버\s*운영|모니터링\s*엔지니어", re.I)),
    ("임베디드/제어", re.compile(r"임베디드|embedded|펌웨어|firmware|rtos|\bplc\b|\bdcs\b|제어\s*개발|자동제어|전장\s*개발|mcu|임베디드\s*sw", re.I)),
    ("개발(기타)", re.compile(r"소프트웨어|software|개발자|developer|프로그래머|programmer|엔지니어|engineer|응용\s*sw|sw\s*개발|s/w|전산|프로그래밍|아키텍트|architect|\babap\b", re.I)),
]
DEV_CATEGORIES = {
    "백엔드", "프론트엔드", "풀스택", "모바일", "AI/ML", "데이터", "보안",
    "QA", "인프라/DevOps", "임베디드/제어", "개발(기타)",
}

_ROLLING_OUT = ("", "상시", "ROLLING")


def now_kst() -> datetime:
    return datetime.now(KST)


def today_kst() -> str:
    return now_kst().date().isoformat()


def iso_kst(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=KST)
    return dt.astimezone(KST).replace(microsecond=0).isoformat()


def normalize_company(name: str) -> str:
    s = (name or "").strip()
    s = re.sub(r"\(주\)|\(유\)|㈜|주식회사|유한회사|\(재\)|\(사\)", " ", s)
    s = re.sub(r",?\s*(Inc\.?|Co\.,?\s*Ltd\.?|Corp\.?|LLC)\s*$", "", s, flags=re.I)
    return re.sub(r"\s+", " ", s).strip()


def normalize_region(raw: str | None) -> str:
    if not raw:
        return "미기재"
    text = str(raw).strip()
    if not text:
        return "미기재"
    if re.search(r"재택|원격|remote|work[\s-]*from[\s-]*home", text, re.I):
        return "재택"
    text = re.sub(r"^대한민국\s*", "", text).strip()
    if text in ("그 외", "그외", "기타"):
        return "미기재"
    for alias, sido in SIDO_ALIASES.items():
        if alias in text:
            return sido
    for sido in SIDO:
        if text.startswith(sido) or (" " + sido) in (" " + text):
            return sido
    for city, sido in CITY_TO_SIDO.items():
        if city in text:
            return sido
    # 한글 주소가 아니면 해외 주소로 본다(예: "1-chome-3-1 ...")
    if not re.search(r"[가-힣]", text):
        return "해외"
    # 17개 시도·주요 도시를 못 찾은 주소는 미기재로 둔다(도로명 첫 토큰을 지역으로 쓰지 않는다)
    return "미기재"


def region_from_title(title: str | None) -> str:
    """제목에 시도·도시 이름이 있으면 지역으로 본다(예: 'JAVA 백엔드 개발자, 부산, 2명')."""
    if not title:
        return "미기재"
    if re.search(r"재택|원격|remote", title, re.I):
        return "재택"
    for alias, sido in SIDO_ALIASES.items():
        if alias in title:
            return sido
    for sido in SIDO:
        if re.search(r"(?:^|[\s\[(/,·])%s(?:[\s\])/,·]|$)" % re.escape(sido), title):
            return sido
    for city, sido in CITY_TO_SIDO.items():
        if city and city in title:
            return sido
    return "미기재"


def parse_deadline(raw: str | None, kind: str | None = None) -> tuple[str | None, str, str]:
    """(deadline ISO(KST) | None, deadline_now, deadline_type) 를 돌려준다."""
    if raw is None or str(raw).strip() == "":
        if kind == "rolling":
            return None, "상시", "ROLLING"
        return None, "미기재", "UNKNOWN"
    text = str(raw).strip()
    low = text.lower()
    if any(tok in low for tok in ROLLING_TOKENS):
        return None, "상시", "ROLLING"
    if _TODAY_RE.match(text):
        return f"{text}T23:59:59+09:00", text, "FIXED"
    m = re.match(r"^(\d{4})[.\-/](\d{1,2})[.\-/](\d{1,2})", text)
    if m:
        y, mo, d = (int(x) for x in m.groups())
        try:
            dt = datetime(y, mo, d, 23, 59, 59, tzinfo=KST)
        except ValueError:
            return None, "미기재", "UNKNOWN"
        return iso_kst(dt), dt.date().isoformat(), "FIXED"
    iso = text.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=KST)
        dt = dt.astimezone(KST)
        # 9999 같은 센티널은 상시로 본다
        if dt.year >= 9999:
            return None, "상시", "ROLLING"
        return iso_kst(dt), dt.date().isoformat(), "FIXED"
    except ValueError:
        if kind == "rolling":
            return None, "상시", "ROLLING"
        return None, text[:20] or "미기재", "UNKNOWN"


def classify_exp(hint: str | None, title: str, text: str = "") -> str:
    """신입 / 신입·경력 / 경력 / 인턴 / 미기재."""
    h = (hint or "").strip().lower()
    if h:
        if h in ("1~3년", "1년미만"):
            return h
        if h in ("인턴", "intern"):
            return "인턴"
        if h in ("신입", "new", "newcomer", "beginner", "entry", "new_comer"):
            return "신입"
        if h in ("신입·경력", "신입/경력", "무관", "new_career", "irrelevant", "not_matter", "any"):
            return "신입·경력"
        if h in ("경력", "experienced", "career", "middle", "senior", "field_difference"):
            return "경력"
    t = f"{title} {text}" if text else title
    if _RE_INTERN.search(title):
        return "인턴"
    if _RE_ANY.search(title):
        return "신입·경력"
    if _RE_NEW.search(title) and _RE_CAREER.search(title):
        # "신입/경력", "경력,신입" 등
        return "신입·경력"
    if _RE_NEW.search(title):
        return "신입"
    if _RE_CAREER.search(title):
        return "경력"
    if _RE_NEW.search(text) and not _RE_CAREER.search(text):
        return "신입"
    if _RE_YEARS.search(title):
        return "경력"
    return "미기재"


def classify_category(title: str, text: str = "") -> str:
    hay = title + " " + (text or "")
    if STRONG_DEV_RX.search(title):
        for name, rx in CATEGORY_RULES:
            if rx.search(title):
                return name
        return "개발(기타)"
    if NON_DEV_RX.search(title):
        return "비개발"
    if re.search(r"개발|development", title, re.I):
        return "개발(기타)"
    return "미분류"


def is_dev_category(category: str, skills: Iterable[str] | None = None) -> bool:
    if category in DEV_CATEGORIES:
        return True
    if category == "미분류" and skills:
        return True
    return False


def short_hash(*parts: str) -> str:
    h = hashlib.sha256("|".join(p or "" for p in parts).encode("utf-8")).hexdigest()
    return h[:16]


def normalize_job(
    raw: RawJob,
    *,
    today: str,
    skill_matchers: list[tuple[str, str, re.Pattern[str]]],
    skill_labels: dict[str, str],
    first_seen: str | None = None,
) -> Job:
    """RawJob → Job. 스킬 추출·마감일·지역·경력·직무를 채운다."""
    title = re.sub(r"\s+", " ", raw.title or "").strip()
    company = normalize_company(raw.company)
    deadline, deadline_now, deadline_type = parse_deadline(raw.deadline_raw, raw.deadline_kind)

    text_blob = "\n".join(
        part for part in [title, raw.stack_raw or "", raw.text_for_skills or ""] if part
    )
    skills = extract_skill_ids(text_blob, skill_matchers)

    category = raw.category_hint or classify_category(title)
    exp_tier = classify_exp(raw.exp_hint, title, (raw.text_for_skills or "")[:400])
    region = normalize_region(raw.region_raw)
    if region == "미기재":
        region = region_from_title(title)

    stack_labels = [skill_labels.get(s, s) for s in skills]
    if raw.stack_raw and not stack_labels:
        stack_labels = [s.strip() for s in re.split(r"[,/|;]+", raw.stack_raw) if s.strip()][:8]
    stack = ", ".join(stack_labels)

    job_id = raw.extra.get("job_id") or f"{raw.source}-{raw.source_job_id}"
    content_hash = short_hash(company, title, raw.url, deadline or "", ",".join(skills))

    return Job(
        job_id=job_id,
        source=raw.source,
        source_job_id=raw.source_job_id,
        company=company,
        title=title,
        url=raw.url,
        deadline=deadline,
        deadline_now=deadline_now,
        deadline_type=deadline_type,
        skills=skills,
        region=region,
        exp_tier=exp_tier,
        group=raw.group or "",
        category=category,
        employment_type=raw.employment_type or "미기재",
        stack=stack,
        process=raw.extra.get("process", ""),
        first_seen=first_seen or today,
        last_seen=today,
        status="ACTIVE",
        content_hash=content_hash,
        extra={k: v for k, v in raw.extra.items() if k not in ("job_id", "process")},
    )


def extract_skill_ids(text: str, matchers: list[tuple[str, str, re.Pattern[str]]]) -> list[str]:
    from .skills import extract_skills

    return extract_skills(text, matchers)


def deadline_passed(job: Job, today: str) -> bool:
    if job.deadline_type != "FIXED":
        return False
    dn = job.deadline_now or ""
    if not _TODAY_RE.match(dn):
        return False
    return dn < today
