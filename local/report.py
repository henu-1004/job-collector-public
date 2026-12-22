"""로컬 개인화 리포트의 HTML 렌더러 (외부 리소스 없는 단일 파일)."""

from __future__ import annotations

import html
from typing import Any


def esc(v: Any) -> str:
    return html.escape(str(v if v is not None else ""), quote=True)


CSS = r"""
:root{
  --ground:#F3F5F8; --card:#FFFFFF; --card-2:#FAFBFC; --fill:#F1F3F6;
  --line:rgba(15,23,42,.07); --line-strong:rgba(15,23,42,.14);
  --text:#111827; --quiet:#64748B; --faint:#94A3B8;
  --accent:#059669; --accent-bg:rgba(5,150,105,.12);
  --violet:#6D5BD0; --violet-bg:rgba(109,91,208,.12);
  --green:#16A34A; --green-bg:rgba(22,163,74,.12);
  --amber:#D97706; --amber-bg:rgba(217,119,6,.13);
  --red:#DC2626; --red-bg:rgba(220,38,38,.11);
  --blue:#2563EB; --blue-bg:rgba(37,99,235,.10);
  --shadow:0 10px 30px rgba(15,23,42,.08);
  --radius:20px;
}
@media (prefers-color-scheme: dark){
  :root{
    --ground:#0D0F13; --card:#161920; --card-2:#1B1F27; --fill:rgba(255,255,255,.06);
    --line:rgba(255,255,255,.08); --line-strong:rgba(255,255,255,.16);
    --text:#F1F5F9; --quiet:#94A3B8; --faint:#64748B;
    --accent:#34D399; --accent-bg:rgba(52,211,153,.14);
    --violet:#A99BF5; --violet-bg:rgba(169,155,245,.16);
    --green:#4ADE80; --green-bg:rgba(74,222,128,.14);
    --amber:#FBBF24; --amber-bg:rgba(251,191,36,.14);
    --red:#F87171; --red-bg:rgba(248,113,113,.14);
    --blue:#93C5FD; --blue-bg:rgba(147,197,253,.14);
    --shadow:0 12px 34px rgba(0,0,0,.45);
  }
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--ground);color:var(--text);
  font-family:Pretendard,"Pretendard Variable",-apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Noto Sans KR",sans-serif;
  font-variant-numeric:tabular-nums;word-break:keep-all;overflow-wrap:break-word;line-height:1.5;
  -webkit-font-smoothing:antialiased}
a{color:inherit}
button{font-family:inherit;color:inherit}

/* hero */
.hero{position:relative;overflow:hidden;background:radial-gradient(900px 380px at 85% -20%,rgba(5,150,105,.42),transparent 60%),
  radial-gradient(700px 300px at -10% 120%,rgba(109,91,208,.30),transparent 60%),linear-gradient(160deg,#0B1220,#111827 60%,#0F172A);
  color:#F8FAFC;padding:34px 20px 30px}
.hero-inner{max-width:1000px;margin:0 auto}
.eyebrow{display:inline-flex;align-items:center;gap:8px;font-size:12px;letter-spacing:.14em;font-weight:700;color:#6EE7B7;
  background:rgba(110,231,183,.10);border:1px solid rgba(110,231,183,.22);padding:5px 12px;border-radius:999px}
.hero h1{margin:14px 0 6px;font-size:clamp(24px,3.4vw,34px);letter-spacing:-.02em;line-height:1.25}
.hero .sub{margin:0;color:#CBD5E1;font-size:14.5px}
.stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin-top:22px}
.stat{background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.10);border-radius:16px;padding:13px 14px;backdrop-filter:blur(4px)}
.stat b{display:block;font-size:26px;line-height:1.1;letter-spacing:-.02em}
.stat span{font-size:12.5px;color:#CBD5E1}
.stat.m b{color:#6EE7B7}.stat.c b{color:#FCD34D}.stat.x b{color:#94A3B8}

/* layout */
.wrap{max-width:1000px;margin:0 auto;padding:0 16px}
main.wrap{padding-top:22px;padding-bottom:60px}
.panel{background:var(--card);border:1px solid var(--line);border-radius:var(--radius);box-shadow:var(--shadow);padding:18px 20px;margin-bottom:16px}
.panel h2{margin:0 0 4px;font-size:16px;letter-spacing:-.01em}
.panel .hint{margin:0 0 12px;color:var(--quiet);font-size:13px}
.chips{display:flex;flex-wrap:wrap;gap:8px}
.chip{display:inline-flex;align-items:center;gap:5px;font-size:12.5px;font-weight:600;padding:4px 10px;border-radius:999px;
  background:var(--fill);color:var(--text);border:1px solid transparent;white-space:nowrap}
.chip.ok{background:var(--green-bg);color:var(--green)}
.chip.miss{background:var(--red-bg);color:var(--red)}
.chip.learn{background:var(--violet-bg);color:var(--violet)}
.chip.count{background:transparent;border-color:var(--line-strong);color:var(--quiet);font-weight:500}
.study-cta{display:inline-flex;align-items:center;gap:6px;margin-top:14px;background:var(--accent);color:#fff;text-decoration:none;
  font-weight:700;font-size:13.5px;padding:9px 14px;border-radius:12px}
.study-cta:hover{filter:brightness(1.06)}

/* toolbar */
.toolbar{position:sticky;top:0;z-index:5;display:flex;flex-wrap:wrap;gap:8px;align-items:center;
  background:color-mix(in srgb,var(--ground) 86%,transparent);backdrop-filter:blur(10px);
  padding:10px 0;margin:6px 0 14px;border-bottom:1px solid var(--line)}
.tabs{display:inline-flex;background:var(--fill);border-radius:12px;padding:3px;gap:2px}
.tabs button{border:0;background:transparent;padding:7px 13px;border-radius:9px;font-size:13.5px;font-weight:600;color:var(--quiet);cursor:pointer}
.tabs button.on{background:var(--card);color:var(--text);box-shadow:0 1px 4px rgba(15,23,42,.14)}
.search{flex:1;min-width:180px}
.search input{width:100%;padding:9px 12px;font-size:14px;border:1px solid var(--line-strong);border-radius:11px;background:var(--card);color:var(--text)}
.search input:focus{outline:2px solid var(--accent);outline-offset:1px;border-color:transparent}

/* job card */
.jobs{display:flex;flex-direction:column;gap:12px}
.job{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--line-strong);border-radius:16px;padding:15px 17px;box-shadow:0 3px 12px rgba(15,23,42,.05)}
.job[data-decision="matched"]{border-left-color:var(--accent)}
.job[data-decision="confirm"]{border-left-color:var(--amber)}
.job[data-decision="excluded"]{border-left-color:var(--faint);opacity:.84}
.job-top{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-bottom:8px}
.badge{display:inline-flex;align-items:center;font-size:11.5px;font-weight:700;padding:3px 9px;border-radius:999px;letter-spacing:.01em}
.badge.matched{background:var(--accent-bg);color:var(--accent)}
.badge.confirm{background:var(--amber-bg);color:var(--amber)}
.badge.excluded{background:var(--fill);color:var(--quiet)}
.badge.dday{background:var(--fill);color:var(--text)}
.badge.dday.urgent{background:var(--red-bg);color:var(--red)}
.badge.dday.soon{background:var(--amber-bg);color:var(--amber)}
.badge.soft{background:var(--blue-bg);color:var(--blue);font-weight:600}
.company{font-size:13px;font-weight:700;color:var(--quiet);letter-spacing:.01em}
.job h3{margin:2px 0 6px;font-size:17px;line-height:1.35;letter-spacing:-.01em}
.job h3 a{text-decoration:none;color:var(--text)}
.job h3 a:hover{color:var(--accent);text-decoration:underline;text-underline-offset:3px}
.meta{font-size:12.5px;color:var(--quiet);display:flex;flex-wrap:wrap;gap:4px 0}
.meta span+span::before{content:"·";margin:0 7px;color:var(--faint)}
.skills{margin:11px 0 4px;display:flex;flex-wrap:wrap;gap:6px}
.sec-label{font-size:11.5px;font-weight:700;color:var(--faint);letter-spacing:.08em;text-transform:uppercase;margin:12px 0 5px}
ul.reasons{margin:0;padding:0;list-style:none;display:flex;flex-direction:column;gap:3px;font-size:13px;color:var(--text)}
ul.reasons li::before{content:"✓";color:var(--accent);font-weight:800;margin-right:7px}
.flags{margin-top:8px;display:flex;flex-direction:column;gap:3px;font-size:12.5px;color:var(--amber)}
.flags.hard{color:var(--red)}
.flags div::before{content:"!";display:inline-block;width:15px;height:15px;line-height:15px;text-align:center;border-radius:50%;
  background:currentColor;color:var(--card);font-weight:800;font-size:10.5px;margin-right:6px;vertical-align:1px}
.project{margin-top:9px;background:var(--card-2);border:1px solid var(--line);border-radius:11px;padding:9px 11px;font-size:12.5px}
.project b{font-size:13px}
.project small{display:block;color:var(--quiet);margin-top:1px}
.job-foot{margin-top:12px;display:flex;flex-wrap:wrap;gap:8px;align-items:center;justify-content:space-between}
.links{display:flex;flex-wrap:wrap;gap:8px}
.btn{display:inline-flex;align-items:center;gap:5px;text-decoration:none;font-size:12.5px;font-weight:700;padding:7px 12px;border-radius:10px;border:1px solid var(--line-strong);background:var(--card);color:var(--text)}
.btn:hover{border-color:var(--accent);color:var(--accent)}
.btn.primary{background:var(--accent);border-color:var(--accent);color:#fff}
.btn.primary:hover{filter:brightness(1.06);color:#fff}
.src-note{font-size:11.5px;color:var(--faint)}

/* excluded compact list */
.excluded-list{display:flex;flex-direction:column;gap:8px}
.exrow{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 10px;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px 13px;font-size:13px}
.exrow .co{font-weight:700;color:var(--quiet)}
.exrow a{text-decoration:none;font-weight:600;color:var(--text)}
.exrow a:hover{color:var(--accent);text-decoration:underline}
.exrow .why{font-size:12px;color:var(--red)}
.empty{text-align:center;color:var(--quiet);padding:34px 10px;font-size:14px}
.section-title{display:flex;align-items:baseline;gap:8px;margin:22px 0 10px}
.section-title h2{margin:0;font-size:18px;letter-spacing:-.01em}
.section-title span{font-size:13px;color:var(--quiet)}
footer{border-top:1px solid var(--line);margin-top:26px;padding:18px 0 0;color:var(--quiet);font-size:12.5px;display:flex;flex-wrap:wrap;gap:8px 16px;justify-content:space-between}
footer a{color:var(--accent);text-decoration:none;font-weight:600}

@media (max-width:640px){
  .stats{grid-template-columns:repeat(2,minmax(0,1fr))}
  .hero{padding:26px 14px 24px}
  .job{padding:13px 14px}
}
@media print{
  .toolbar,.study-cta,.btn{display:none!important}
  body{background:#fff}
  .hero{background:#111827!important;-webkit-print-color-adjust:exact;print-color-adjust:exact}
  .job{break-inside:avoid;box-shadow:none}
}
"""

JS = r"""
(function(){
  var state={tab:'all',q:''};
  var tabs=document.querySelectorAll('.tabs button');
  var input=document.getElementById('search');
  function apply(){
    document.querySelectorAll('.job').forEach(function(el){
      var okTab=state.tab==='all'||el.dataset.decision===state.tab;
      var okQ=!state.q||(el.dataset.hay||'').indexOf(state.q)>=0;
      el.hidden=!(okTab&&okQ);
    });
    document.querySelectorAll('.excluded-wrap').forEach(function(w){
      w.hidden=!(state.tab==='all'||state.tab==='excluded');
    });
    document.querySelectorAll('.group-wrap').forEach(function(g){
      var has=Array.from(g.querySelectorAll('.job')).some(function(e){return !e.hidden});
      g.hidden=!has;
    });
  }
  tabs.forEach(function(b){b.addEventListener('click',function(){
    state.tab=b.dataset.tab;
    tabs.forEach(function(x){x.classList.toggle('on',x===b)});
    apply();
  })});
  if(input){input.addEventListener('input',function(){state.q=input.value.trim().toLowerCase();apply();});}
})();
"""


def _skill_chip(sid: str, label: str, kind: str) -> str:
    sign = {"ok": "✓", "miss": "+", "learn": "△"}.get(kind, "")
    title = {"ok": "보유 스택", "miss": "부족 스택", "learn": "학습 중/예정"}.get(kind, "")
    return f'<span class="chip {kind}" title="{title}">{sign} {esc(label)}</span>'


def _render_job(r: dict[str, Any], labels: dict[str, str]) -> str:
    decision = r["decision"]
    dday = r["dday"]
    dcls = "urgent" if dday is not None and 0 <= dday <= 1 else ("soon" if dday is not None and 2 <= dday <= 3 else "")
    dlabel = ""
    if r.get("deadline_type") == "ROLLING":
        dlabel = "상시"
    elif dday is not None:
        dlabel = "마감" if dday < 0 else ("오늘 마감" if dday == 0 else ("내일 마감" if dday == 1 else f"D-{dday}"))
    elif r.get("deadline_now"):
        dlabel = str(r["deadline_now"])
    else:
        dlabel = "기한 미기재"

    chips = []
    for s in r["matched_skills"]:
        chips.append(_skill_chip(s, labels.get(s, s), "ok"))
    for s in r["learning_skills"]:
        chips.append(_skill_chip(s, labels.get(s, s), "learn"))
    for s in r["missing_skills"]:
        chips.append(_skill_chip(s, labels.get(s, s), "miss"))

    reasons_html = ""
    if r["reasons"]:
        reasons_html = '<div class="sec-label">매칭 사유</div><ul class="reasons">' + "".join(
            f"<li>{esc(x)}</li>" for x in r["reasons"]
        ) + "</ul>"

    flags_html = ""
    if r["noise_flags"]:
        flags_html += '<div class="flags hard">' + "".join(f"<div>노이즈 컷 — {esc(x)}</div>" for x in r["noise_flags"]) + "</div>"
    if r["soft_flags"]:
        flags_html += '<div class="flags">' + "".join(f"<div>확인 필요 — {esc(x)}</div>" for x in r["soft_flags"]) + "</div>"

    projects_html = ""
    if r["projects"]:
        projects_html = '<div class="sec-label">지원서에 쓸 소재</div>' + "".join(
            f'<div class="project"><b>{esc(p["name"])}</b> <span class="src-note">{esc(p["why"])}</span>'
            + (f'<small>{esc(p["summary"])}</small>' if p.get("summary") else "")
            + "</div>"
            for p in r["projects"]
        )

    study_btn = ""
    if r["study_url"] and (r["missing_skills"] or r["learning_skills"]):
        study_btn = f'<a class="btn primary" href="{esc(r["study_url"])}" target="_blank" rel="noopener">부족 스택 study-deck에서 보기 →</a>'

    hay = " ".join([r["company"], r["title"], r["region"], r["category"], r["exp_tier"], " ".join(r["skills"])]).lower()
    label = r["decision_label"]
    return f'''<article class="job" data-decision="{decision}" data-hay="{esc(hay)}">
  <div class="job-top">
    <span class="badge {decision}">{esc(label)}</span>
    <span class="badge dday {dcls}">{esc(dlabel)}</span>
    <span class="badge soft">{esc(r["exp_tier"])}</span>
    <span class="badge soft">{esc(r["category"])}</span>
  </div>
  <div class="company">{esc(r["company"])}</div>
  <h3><a href="{esc(r["url"])}" target="_blank" rel="noopener">{esc(r["title"])} ↗</a></h3>
  <div class="meta"><span>{esc(r["region"])}</span><span>{esc(r["employment_type"])}</span><span>마감 {esc(r["deadline_now"] or "미기재")}</span><span>출처 {esc(r["source"])}</span></div>
  {('<div class="skills">' + "".join(chips) + "</div>") if chips else ""}
  {reasons_html}
  {flags_html}
  {projects_html}
  <div class="job-foot">
    <div class="links">{study_btn}<a class="btn" href="{esc(r["url"])}" target="_blank" rel="noopener">원문 공고 ↗</a></div>
  </div>
</article>'''


def _render_excluded_row(r: dict[str, Any]) -> str:
    why = r["noise_flags"] or r["soft_flags"]
    return (
        f'<div class="exrow"><span class="co">{esc(r["company"])}</span>'
        f'<a href="{esc(r["url"])}" target="_blank" rel="noopener">{esc(r["title"])}</a>'
        f'<span class="why">{esc(" · ".join(why[:3]))}</span></div>'
    )


def render_html(report: dict[str, Any]) -> str:
    from .match import _load_skill_tags

    _tags, labels, _ = _load_skill_tags()
    prof = report["profile"]
    s = report["summary"]
    items = report["items"]
    matched = [r for r in items if r["decision"] == "matched"]
    confirm = [r for r in items if r["decision"] == "confirm"]
    excluded = [r for r in items if r["decision"] == "excluded"]

    matched_cards = "\n".join(_render_job(r, labels) for r in matched) or '<div class="empty">조건에 맞는 추천 공고가 없어요. 프로필의 보유 스택·희망 지역을 넓혀 보세요.</div>'
    confirm_cards = "\n".join(_render_job(r, labels) for r in confirm) or '<div class="empty">확인 필요 공고가 없어요.</div>'
    excluded_rows = "\n".join(_render_excluded_row(r) for r in excluded) or '<div class="empty">노이즈 컷으로 걸러진 공고가 없어요.</div>'

    missing_chips = "".join(
        f'<span class="chip miss">{esc(x["label"])} <span class="chip count">{x["count"]}</span></span>'
        for x in s["top_missing_skills"]
    ) or '<span class="src-note">부족 스택 집계 없음</span>'
    matched_skill_chips = "".join(
        f'<span class="chip ok">{esc(x["label"])} <span class="chip count">{x["count"]}</span></span>'
        for x in s["top_matched_skills"]
    )

    headline = f'{prof["name"]}님의 공고 매칭 리포트'
    sub = " · ".join(x for x in [prof.get("headline"), f"기준일 {report.get('today')}", f"수집 시각 {report.get('as_of') or '알 수 없음'}"] if x)
    study_cta = ""
    if s.get("study_url") and s["top_missing_skills"]:
        study_cta = f'<a class="study-cta" href="{esc(s["study_url"])}" target="_blank" rel="noopener">부족 스택 study-deck에서 공부하기 →</a>'

    return f'''<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>{esc(headline)}</title>
<style>{CSS}</style>
</head>
<body>
<header class="hero">
  <div class="hero-inner">
    <span class="eyebrow">LOCAL MATCH REPORT · 비AI 규칙 매칭</span>
    <h1>{esc(headline)}</h1>
    <p class="sub">{esc(sub)}</p>
    <div class="stats" role="group" aria-label="요약">
      <div class="stat"><b>{s['total']}</b><span>수집 공고 전체</span></div>
      <div class="stat m"><b>{s['matched']}</b><span>추천 매칭</span></div>
      <div class="stat c"><b>{s['confirm']}</b><span>확인 필요</span></div>
      <div class="stat x"><b>{s['excluded']}</b><span>노이즈 컷</span></div>
    </div>
  </div>
</header>

<main class="wrap">
  <section class="panel" aria-label="부족 스택 학습 추천">
    <h2>자주 부족한 스택</h2>
    <p class="hint">매칭·확인 필요 공고에서 내 보유 스택 밖에 있는 요구 스택을 세었어요. 상위 스택은 study-deck 딥링크로 바로 이어집니다.</p>
    <div class="chips">{missing_chips}</div>
    {('<div class="sec-label">자주 겹친 보유 스택</div><div class="chips">' + matched_skill_chips + '</div>') if matched_skill_chips else ''}
    {study_cta}
  </section>

  <nav class="toolbar" aria-label="필터">
    <div class="tabs" role="tablist">
      <button type="button" class="on" data-tab="all">전체</button>
      <button type="button" data-tab="matched">추천 매칭 {len(matched)}</button>
      <button type="button" data-tab="confirm">확인 필요 {len(confirm)}</button>
      <button type="button" data-tab="excluded">노이즈 컷 {len(excluded)}</button>
    </div>
    <div class="search"><input id="search" type="search" placeholder="회사·직무·스택 검색" aria-label="검색"></div>
  </nav>

  <section class="group-wrap" aria-label="추천 매칭">
    <div class="section-title"><h2>추천 매칭</h2><span>보유 스택·직무·경력·지역이 맞고 노이즈 컷에 걸리지 않은 공고 · {len(matched)}건</span></div>
    <div class="jobs">
      {matched_cards}
    </div>
  </section>

  <section class="group-wrap" aria-label="확인 필요">
    <div class="section-title"><h2>확인 필요</h2><span>지원 전 한 번 더 확인할 항목이 있는 공고 · {len(confirm)}건</span></div>
    <div class="jobs">
      {confirm_cards}
    </div>
  </section>

  <section class="excluded-wrap" aria-label="노이즈 컷">
    <div class="section-title"><h2>노이즈 컷</h2><span>기피 키워드·경력 요구·직무 불일치로 걸러진 공고 · {len(excluded)}건</span></div>
    <div class="excluded-list">
      {excluded_rows}
    </div>
  </section>

  <footer>
    <span>데이터: {esc(report.get('jobs_file') or 'jobs_live.json')} · 기준일 {esc(report.get('today'))} · 프로필: {esc(prof['name'])}</span>
    <span><a href="https://henu-1004.github.io/study-deck/" target="_blank" rel="noopener">Study Deck</a> · 로컬에서만 생성된 리포트입니다(외부 전송 없음)</span>
  </footer>
</main>
<script>{JS}</script>
</body>
</html>
'''


if __name__ == "__main__":  # pragma: no cover
    import sys

    print("python -m local.match 로 실행하세요.", file=sys.stderr)
