# job-collector-public

공개적으로 허용된 소스(기업 ATS 공개 채용 페이지 + 랠릿 공개 목록 JSON + 공공 API 구조)만 수집해
`data/jobs_live.json` 으로 정규화하는 채용 공고 수집기입니다.
비공개 개인 수집기(`henu-1004/job-collector`)와는 저장소·데이터가 완전히 분리되어 있습니다.

- **매일 03:17 KST** GitHub Actions cron(`17 18 * * *`)으로 자동 수집
- 수집 → 정규화 → 중복 제거 → 직전 실행과 병합 → **CI 출력 게이트** → `data/jobs_live.json` 커밋
- **공개 잡보드 (GitHub Pages)**: <https://henu-1004.github.io/job-collector-public/> — `public_web: true` 소스만 노출하는 정적 검색·필터 페이지 (`index.html`·`style.css`·`app.js`)
- **로컬 개인화 매칭**(`local/`) — 내 프로필과 대조해 보유/부족 스택·매칭 사유·노이즈 컷을 로컬 HTML/JSON 리포트로 출력

> ⚠️ 이 저장소에는 잡코리아·사람인 웹·원티드 웹·점핏·인크루트·그룹바이·직행·캐치 등
> **약관상 자동 수집이 금지되거나 robots 가 막는 사이트의 수집 코드가 없습니다.** 자세한 목록은
> [`config/source-registry.json`](config/source-registry.json)의 `excluded_sources` 참고.

---

## 1. 수집 소스 (2026-12-22 실측)

| id | 소스 | 방식 | 이번 실행 원시 수집 | 정규화 후 유지 | 비고 |
|---|---|---|---:|---:|---|
| `greeting-ats` | 그리팅 기업 공개 채용 페이지 18곳 | `/ko/home` SSR `__NEXT_DATA__` 의 `openings` 쿼리 | 511 | 131 | 개발 직무 후보에 한해 상세 페이지로 스킬 태그 보강(실행당 최대 25) |
| `ninehire-ats` | 나인하이어 기업 공개 채용 페이지 9곳 | `/job_posting`·`/recruit`·`/careerboard` SSR `jobPostingsFallback` | 59 | 24 | 상세 `/job_posting/{addressKey}` 로 스킬 보강(최대 20) |
| `midas-recruiter` | 마이다스 인재경영 52개사 | `POST api-recruiter.recruiter.co.kr/position/v1/jobflex` (`prefix` 헤더) | 1,003 | 21 | 목록 JSON 만 사용(상세는 클라이언트 렌더링) |
| `rallit` | 랠릿 공개 목록 JSON | `GET www.rallit.com/api/v1/position?keyword=백엔드\|Java\|Spring` | 113 | 111 | **메타데이터 + 원문 링크아웃만**. 약관상 복제·타인 제공 금지 → 저속·1일 1회 |
| `data-go-kr` | data.go.kr 공공 API (15125273·15156780) | 구조만 준비 | 0 | 0 | `DATA_GO_KR_API_KEY` 미설정 시 `NOT_CONFIGURED` 로 건너뜀 |

- 합계(2026-12-22 실행): 원시 1,686건 → 개발 직군·마감 유효·중복 제거 후 **287건**
  (`data/jobs_live.json`).
- robots.txt 는 수집 전 확인했고 확인일을 `config/source-registry.json` 에 기록했습니다
  (그리팅 `Allow: /`·`ai-train=no`, 나인하이어 `Allow: /_backend/`·`Disallow: /api/`,
  마이다스 `Allow: /`, 랠릿 `Allow: /`).
- 요청 예절: 정직한 User-Agent(`job-collector-public/0.1 (+저장소 URL)`), 호스트당 0.8~1.0초 간격,
  순차 호출, 5xx 만 지수 백오프 재시도. 프록시 로테이션·CAPTCHA 우회·로그인 자동화 없음.
- 그리팅·마이다스 시드 일부는 [`KIMDONGWOOK12/job-radar`](https://github.com/KIMDONGWOOK12/job-radar)(MIT)의
  `companies.yaml` 을 참고해 **2026-12-22 현재 실제 응답이 확인된 호스트만** 남겼습니다.

### 수집하지 않는 소스

잡코리아, 사람인 웹, 원티드 웹 내부 API, 점핏(사람인 약관 통합), 인크루트, 그룹바이, 직행, 캐치,
커리어링크·라운드HR 기업 서브도메인. 사유는 `config/source-registry.json` 참고.

---

## 2. 디렉터리 구조

```
job-collector-public/
├── adapters/public/          # 공개 소스 어댑터 (greeting, ninehire, midas, rallit, data_go_kr)
├── core/
│   ├── http.py               # 정직한 UA·호스트 간격·재시도 HTTP
│   ├── skills.py             # skills.json 사전 로딩·키워드 추출
│   ├── normalize.py          # 마감일·지역·경력·직무 분류·스킬 추출·정규화
│   ├── gate.py               # CI 출력 게이트 (0건 / 직전 대비 -50% → 차단)
│   ├── models.py             # RawJob / Job
│   └── pipeline.py           # 수집→정규화→중복제거→병합→게이트→저장 (python -m core.pipeline)
├── config/
│   ├── source-registry.json  # 허용 소스·enabled·robots 확인일·약관 메모·제외 소스
│   ├── seeds.json            # 그리팅 18 · 나인하이어 9 · 마이다스 52 시드, 랠릿 키워드
│   └── skills.json           # 스킬 태그 사전(정규 id·표시 라벨·별칭). job-board 와 같은 형식
├── local/                    # 로컬 개인화 매칭 (커밋에 쓰지 않는 개인 프로필·리포트는 .gitignore)
│   ├── profile.example.json  # 프로필 템플릿 → local/profile.json 으로 복사해 사용
│   ├── match.py              # python -m local.match
│   └── report.py             # HTML 리포트 렌더러
├── core/public_export.py     # 공개 화면·외부 연동용 공개 공고 투영 (python -m core.public_export)
├── index.html · style.css · app.js   # 공개 잡보드 (GitHub Pages 정적 웹)
├── data/jobs_live.json       # 수집 결과(자동 갱신, 커밋됨)
├── tests/                    # 표준 라이브러리 unittest
└── .github/workflows/collect.yml
```

---

## 3. 빠른 시작

Python 3.11+ · 표준 라이브러리만 사용(설치할 패키지 없음).

```bash
# 1) 단위 테스트
python -m unittest discover -s tests -t . -v

# 2) 전체 수집 (약 3분 — 소스별 간격을 지키느라 순차 호출)
python -m core.pipeline --profile public --out data/jobs_live.json

# 특정 소스만 로컬 점검(부분 실행: 게이트 비교를 하지 않고 지정 파일에 씀)
python -m core.pipeline --only-source rallit --out /tmp/rallit.json
python -m core.pipeline --only-source greeting-ats --dry-run

# 3) 로컬 개인화 매칭
cp local/profile.example.json local/profile.json   # 본인 값으로 수정
python -m local.match                              # → local/report.html, local/report.json
```

`python -m local.match --help` 옵션: `--jobs`, `--profile`, `--out-html`, `--out-json`, `--today YYYY-MM-DD`.

---

## 4. 수집 파이프라인 규칙

1. **정규화** (`core/normalize.py`)
   - `deadline`(KST ISO)·`deadline_now`·`deadline_type`(`FIXED`/`ROLLING`/`UNKNOWN`, 상시·채용시 마감 → `ROLLING`)
   - `skills[]` — `config/skills.json` 사전의 단어 경계 매칭(`java` 가 `javascript` 에 걸리지 않음)
   - `exp_tier` — `신입` / `신입·경력` / `1~3년` / `경력` / `인턴` / `미기재`
   - `category` — `백엔드` / `프론트엔드` / `풀스택` / `AI/ML` / `데이터` / `보안` / `QA` /
     `인프라/DevOps` / `임베디드/제어` / `모바일` / `개발(기타)` / `비개발` / `미분류`
   - `region` — 17개 시도 단위(+`재택`·`해외`·`미기재`). 주소가 없으면 제목의 도시명으로 보강
   - `first_seen` / `last_seen`(KST 날짜), `status`(`ACTIVE`), `content_hash`
2. **중복 제거** — 확정 키는 `source + source_job_id` 뿐입니다(`job_id` 예: `greeting-oci-249136`,
   `rallit-8436`). `content_hash` 로 서로 다른 공고를 합치지 않습니다.
3. **직전 실행과 병합**
   - 이전 `jobs_live.json` 에 있던 `job_id` 는 `first_seen` 을 유지합니다.
   - 소스가 `FAILED`/`DEGRADED`(또는 `NOT_CONFIGURED`·이번에 disabled)이면 그 소스의 직전 정상분을
     그대로 유지합니다. **수집 결과에 없다고 즉시 마감 처리하지 않습니다.**
   - `PARTIAL`(일부 회사 실패)이면 실패한 회사(`seed`)의 직전 공고만 유지합니다.
   - 마감일이 지난 공고는 `items` 에서 빠집니다.
4. **CI 출력 게이트** (`core/gate.py`) — 새 `items` 가 0건이거나 직전 대비 50% 미만이면
   **종료코드 1로 실패**하고 기존 `data/jobs_live.json`(직전 정상분)을 덮어쓰지 않습니다.
5. **직군 필터** — 기본은 개발 직군만 유지합니다(비개발 제목은 제외). `--all-categories` 로 끌 수 있습니다.

### `data/jobs_live.json` 스키마

```json
{
  "schema_version": "2",
  "profile": "public",
  "generated_at": "2026-12-22T17:33:00+09:00",
  "as_of": "2026-12-22T17:33:00+09:00",
  "today": "2026-12-22",
  "item_count": 287,
  "previous_item_count": 290,
  "source_status": [
    {"source": "greeting-ats", "status": "SUCCESS", "last_success_at": "2026-12-22T17:33:00+09:00",
     "fetched": 511, "kept": 131, "new": 0, "carried": 0, "error": null}
  ],
  "items": [
    {
      "job_id": "greeting-oci-249136", "source": "greeting-ats", "source_job_id": "greeting:oci:249136",
      "company": "OCI", "title": "Java 백엔드 신입 개발자", "url": "https://oci.career.greetinghr.com/ko/o/249136",
      "deadline": "2026-12-31T23:59:59+09:00", "deadline_now": "2026-12-31", "deadline_type": "FIXED",
      "skills": ["java", "spring-boot"], "region": "서울", "exp_tier": "신입", "group": "대기업",
      "category": "백엔드", "employment_type": "정규직", "stack": "Java, Spring Boot", "process": "",
      "first_seen": "2026-12-22", "last_seen": "2026-12-22", "status": "ACTIVE", "content_hash": "…"
    }
  ]
}
```

`source_status[].status` 값: `SUCCESS` · `PARTIAL` · `DEGRADED`(0건 추출) · `FAILED` · `NOT_CONFIGURED`.

---

## 5. 로컬 개인화 매칭 (`local/`)

공개 수집 결과를 내 프로필과 대조해 **로컬에서만** 리포트를 만듭니다. 외부 전송·AI 호출 없음.

```bash
cp local/profile.example.json local/profile.json
# profile.json 을 본인 스택·지역·기피 키워드로 수정
python -m local.match
# → local/report.html  (브라우저로 열기)
# → local/report.json
```

`local/profile.json` 과 리포트는 `.gitignore` 로 커밋에서 빠집니다.

### 프로필 필드

| 키 | 설명 |
|---|---|
| `name`, `headline`, `career` | 표시 이름·한 줄 소개·경력(`신입`) |
| `target_roles` | 제목에서 찾을 직무 키워드(백엔드·서버·Java·Spring…) |
| `regions.preferred` / `acceptable` / `remote_ok` | 우선 지역(부산·경남·울산) / 허용 지역(수도권…) / 재택 허용 |
| `owned_skills` | 보유 스택 id (`config/skills.json` 의 id) |
| `learning_skills` | 학습 중/예정 스택 — 부족 스택과 구분해 표시 |
| `preferred_domains` | 금융·핀테크·선박·항만·제조·공공·AI 등 도메인 키워드 |
| `avoid_keywords` | 제목·회사·고용형태에 있으면 노이즈 컷 (파견·SI·SM·유지보수·영업·계약직·인턴…) |
| `avoid_company_keywords` | 기피 기업명 |
| `projects[]` | `skills`·`domains`·`summary` — 공고와 겹치면 "지원서에 쓸 소재"로 추천 |

### 판정 규칙 (자동 점수·S/A/B 등급 없음)

- **추천 매칭 (`matched`)**: 직무·스택이 맞고 경력 요구·기피 키워드·지역 등 확인 필요 사유가 없음
- **확인 필요 (`confirm`)**: 인접 직무(프론트·보안·AI 등), 지역 비선호, 경력 1년 표기 등
- **노이즈 컷 (`excluded`)**: 경력 요구(`경력`·`1~3년`·제목 "N년 이상"), 기피 키워드·기피 기업, 비개발, 직무·스택 불일치, 마감 지남
- 각 공고에 `matched_skills`(보유) · `missing_skills`(부족) · `learning_skills`(학습 중) ·
  `reasons[]`(매칭 사유) · `noise_flags[]` · `soft_flags[]` · `projects[]`(쓸 소재) ·
  `study_url`(부족 스택 → `https://henu-1004.github.io/study-deck/?skills=…`) 를 담습니다.
- 리포트 상단의 "자주 부족한 스택"은 매칭·확인 필요 공고에서 센 요구 스택이며 study-deck 딥링크로 이어집니다.

### 2026-12-22 예시 실행 결과 (예시 프로필 기준)

- 수집 공고 287건 → **추천 매칭 14 · 확인 필요 7 · 노이즈 컷 266**
- 부족 스택 Top: 보안 11 · DevOps/SRE 9 · LLM 8 · CI/CD 5 · Node.js 5
- 추천 매칭 예: 컨테인어스(부산) JAVA 백엔드 · 드림어스컴퍼니 콘텐츠 플랫폼 백엔드(신입) ·
  위브솔루션즈 AI 백엔드(Java/Spring, LLM) · 아우토크립트 FMS 백엔드(신입) · 카카오모빌리티 백엔드

---

## 6. 시드 확장하기

`config/seeds.json` 에 항목을 추가하면 됩니다.

```json
// greeting
{"name": "회사명", "host": "회사.career.greetinghr.com", "category": "대기업"}
// ninehire  (path: /job_posting | /recruit | /careerboard 중 실제 경로)
{"name": "회사명", "host": "회사.ninehire.site", "path": "/recruit", "category": "중소"}
// midas
{"name": "회사명", "host": "회사.recruiter.co.kr", "category": "대기업 계열사"}
```

추가 전에 해당 서브도메인의 `robots.txt` 가 목록·상세 경로를 허용하는지 확인하고
`config/source-registry.json` 의 `robots_checked_at` 을 갱신하세요.

---

## 7. 자동화 (GitHub Actions)

`.github/workflows/collect.yml`

- `schedule: cron '17 18 * * *'` → **매일 03:17 KST** (정각 회피)
- `workflow_dispatch` 입력: `dry_run`(커밋 안 함), `all_categories`
- `concurrency: job-collector-public` (`cancel-in-progress: false`) — 동시 실행 방지
- 단위 테스트 → `python -m core.pipeline` → 게이트 통과 시에만 `data/jobs_live.json` 커밋·푸시
- `DATA_GO_KR_API_KEY` 는 저장소 Secret 으로 넣을 때만 사용(없으면 건너뜀)

---

## 8. 공개 잡보드 (GitHub Pages)

- **주소**: <https://henu-1004.github.io/job-collector-public/>
- **구성**: 저장소 루트의 정적 파일(`index.html` · `style.css` · `app.js`) + `.nojekyll`. 서버·DB·로그인·빌드 없음. GitHub Pages 소스 = `main` 브랜치 루트(`/`).
- **자동 반영**: `.github/workflows/collect.yml` 이 매일 03:17 KST 수집 후 커밋하는 `data/jobs_live.json` 을 페이지가 직접 읽는다(워크플로 파일은 수정하지 않음 — GitHub App 에 `workflows` 권한이 없다). `main` 커밋 → GitHub Pages 자동 배포 → 다음 방문 시 반영.
- **공개 필터(핵심)**: 페이지는 `config/source-registry.json` 의 `sources[].public_web === true` 인 소스만 렌더링한다. 레지스트리를 못 읽으면 아무 공고도 그리지 않는다(fail-closed). `data/jobs_live.json` 에는 모든 소스가 있지만, 공개 화면에는 허용 소스만 화이트리스트 필드로 투영한다.

### 8.1 소스별 공개 재배포 검토 (2026-12-23)

| 소스 | 공개 노출 | 근거 |
|---|---|---|
| `greeting-ats` 그리팅 | ✅ `public_web: true` | 기업회원 통합 이용약관(2026-05-01 시행)에 제3자 공개 재배포 금지 조항 없음(제15조② 공고문 저작권은 기업 회원 귀속, 약관 의무는 기업회원 대상). robots.txt: `User-agent: *` `Allow: /`, `Content-Signal: search=yes, ai-train=no, use=reference`. 메타데이터+원문 링크만 노출, 본문 미저장·미노출. |
| `data-go-kr` 공공 API | ✅ `public_web: true` | data.go.kr 이용허락범위 제한 없음(공공누리 제1유형 상당) — 출처 표시. (`DATA_GO_KR_API_KEY` 설정 시 수집) |
| `ninehire-ats` 나인하이어 | ❌ `public_web: false` | 이용약관 제17조⑥: 회사가 DB 제작자로서 권리 보유, 크롤링·미러링 등 대규모 기계적 이용 엄격 금지. 제19조④: 기업회원의 무단 복제·타인 제공 금지. |
| `midas-recruiter` 마이다스 | ❌ `public_web: false` | 공개 약관·정책 문서를 확인할 수 없음(B2B, 기업 채용 페이지 약관 링크 없음). 약관 불명확 → 제외. |
| `rallit` 랠릿 | ❌ `public_web: false` | 개인회원 이용약관: 회사 사전 동의 없이 얻은 정보 복사·복제·번역·출판·방송·타인 제공 금지. |

- 플래그(`public_web`)를 바꾸면 사이트와 `core.public_export` 가 같은 기준으로 즉시 반영한다. 약관·robots 재검토 후 갱신하고 `public_web_reviewed_at` 을 남긴다.
- 제외 소스도 `data/jobs_live.json` 에는 남는다(로컬 개인화 `local/match` 흐름 유지). 공개 화면·외부 연동용 사본이 필요하면 아래 export 로 만든다.

### 8.2 공개 공고 스키마 (`PublicJob`, `jobs_public.json`)

```json
{
  "schema_version": "1", "kind": "public_jobs", "profile": "public-web",
  "source_as_of": "2026-12-23T08:00:43+09:00", "public_sources": ["data-go-kr", "greeting-ats"],
  "item_count": 131,
  "items": [{
    "source": "greeting-ats", "job_id": "greeting-oci-249136",
    "company": "OCI", "title": "Java 백엔드 신입 개발자", "category": "백엔드",
    "region": "서울", "exp_tier": "신입", "skills": ["java", "spring-boot"],
    "deadline_now": "2026-12-31", "deadline_type": "FIXED",
    "url": "https://oci.career.greetinghr.com/ko/o/249136",
    "first_seen": "2026-12-22", "last_seen": "2026-12-23"
  }]
}
```

- 화이트리스트: `company` 회사명 · `title` 직무/공고명 · `category` 직무 분류 · `region` 지역 · `exp_tier` 경력 · `skills` 기술 스택(skills.json id) · `deadline_now`·`deadline_type` 마감일(`FIXED`/`ROLLING`/`UNKNOWN`) · `url` 원문 링크 (+ `source`, `job_id`, `first_seen`, `last_seen`).
- 개인별 추천 등급(S/A/B)·지원 이력·프로필 등 개인정보는 스키마에 없다.
- 생성: `python -m core.public_export --in data/jobs_live.json --out data/jobs_public.json` (같은 `public_web` 기준·같은 화이트리스트). `data/jobs_public.json` 은 자동 커밋하지 않고 필요할 때 생성한다 — 정본은 `data/jobs_live.json` + `public_web` 플래그.
- 공개 페이지 딥링크(필터 쿼리): `?q=` 검색어 · `?cat=` 직무 · `?region=` 지역 · `?exp=` 경력 · `?skill=` 스킬 id · `?deadline=all` 마감 포함 · `?sort=deadline|recent|company`.
- **기술 스택 칩 → Study Deck**: 카드의 기술 스택 칩은 `https://henu-1004.github.io/study-deck/?skills=<skill id>` 로 이동한다(예: `?skills=java`). 상단 필터 바의 기술 스택 드롭다운과 빠른 칩은 공개 보드 안에서의 필터다.

### 8.3 서비스 간 책임 분리 (확장 대비)

| 서비스 | 책임 | 공개 공고 데이터 사용 |
|---|---|---|
| `job-collector-public` (이 저장소) | 공개 소스 수집·정규화·공개 잡보드 서빙 | 원본 `data/jobs_live.json` + `public_web` 필터의 정본 |
| `job-collector` (비공개) | 개인용 수집기 | 사용하지 않음(분리 유지) |
| `job-board` (개인화) | 개인 프로필·등급·지원 이력 | 사용하지 않음(분리 유지) |
| `자소서랍` (계획) | 사용자 프로필·지원 이력·매칭 | `jobs_public.json` 또는 딥링크(`?skill=java&region=부산`)로 공개 공고를 소비. 매칭·프로필은 자소서랍 책임 |
| `Study Deck` | 스택별 학습 | 카드의 기술 스택 칩이 `https://henu-1004.github.io/study-deck/?skills=<skill id>` 로 이동 (Study Deck 쪽에서 `?skills=`·`?q=` 쿼리 필터 수신) |

### 8.4 한계·주의

- GitHub 연결 앱에 `workflows` 권한이 없어 `.github/workflows/collect.yml` 을 수정하지 않았다. 그래서 파이프라인 대신 페이지가 `data/jobs_live.json` 을 읽어 클라이언트에서 allowlist·화이트리스트로 투영한다. (워크플로 권한이 생기면 `core.public_export` 로 `data/jobs_public.json` 을 커밋하도록 전환할 수 있다 — 페이지는 그대로 둬도 된다.)
- 공개 저장소의 `data/jobs_live.json` 자체에는 제외 소스(나인하이어·마이다스·랠릿)도 들어 있다(기존부터 공개 저장소에 있던 파일). 공개 화면과 export 에서는 빠진다.
- 공개 화면은 비영리·출처 표시·원문 링크아웃을 전제로 한다. 수익화·대량 재배포는 하지 않는다.

---

## 9. 확인 필요 · 한계

- **data.go.kr 공공 API**: 키가 없어 실제 응답 스키마를 실측하지 못했습니다. `adapters/public/data_go_kr.py` 는
  방어적 파서 골격만 있고, 키 발급 후 필드 매핑 검증이 필요합니다.
- **마이다스 상세**: 상세 페이지가 클라이언트 렌더링이라 스킬 태그가 제목·태그에서만 추출됩니다.
- **그리팅·나인하이어 스킬 태그**: 상세 페이지 본문을 스킬 추출에만 쓰고 출력에는 본문을 넣지 않습니다.
  상세 조회는 실행당 예산(그리팅 25·나인하이어 20·랠릿 18)으로 제한되므로 일부 공고는 `skills` 가 비어 있습니다.
- **랠릿**: 약관의 복제·타인 제공 금지 조항을 고려해 메타데이터+링크아웃만 저장합니다. 공개적 재배포·대량
  덤프 용도로 확장하지 마세요.
- robots·약관은 바뀔 수 있으므로 정기적으로 재확인이 필요합니다(기록일 2026-12-22).
