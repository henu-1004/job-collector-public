/* Public Job Board (job-collector-public)
 * - 정적 페이지: 서버·DB·로그인 없이 GitHub Pages 에서 동작
 * - data/jobs_live.json 을 읽어 config/source-registry.json 의 public_web=true 소스만 노출 (fail-closed)
 * - 공개 필드 화이트리스트(회사명·직무·지역·경력·기술 스택·마감일·원문 링크)만 투영한다
 */
(function () {
  'use strict';

  var DATA_URL = 'data/jobs_live.json';
  var REGISTRY_URL = 'config/source-registry.json';
  var SKILLS_URL = 'config/skills.json';
  var PAGE = 30;
  var KST_MS = 9 * 3600 * 1000;
  // 카드의 기술 스택 칩 → Study Deck 해당 스킬 학습 화면 (?skills=<skill id>)
  var STUDY_DECK_URL = 'https://henu-1004.github.io/study-deck/';
  var SHORT_SOURCE = {
    'greeting-ats': '그리팅 기업 채용 페이지',
    'ninehire-ats': '나인하이어 기업 채용 페이지',
    'midas-recruiter': '마이다스 인재경영',
    'rallit': '랠릿',
    'data-go-kr': '공공데이터포털 (data.go.kr)'
  };
  var EXP_ORDER = ['신입', '신입·경력', '1~3년', '경력', '인턴', '미기재'];

  var $ = function (id) { return document.getElementById(id); };
  var esc = function (s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  };

  function kstTodayKey() {
    return new Date(Date.now() + KST_MS).toISOString().slice(0, 10);
  }
  function dateKey(s) {
    var m = String(s || '').match(/^(\d{4})-(\d{2})-(\d{2})/);
    return m ? m[0] : '';
  }
  function dayNum(key) {
    var p = key.split('-').map(Number);
    return Math.floor(Date.UTC(p[0], p[1] - 1, p[2]) / 86400000);
  }
  function dday(key) {
    return key ? dayNum(key) - dayNum(kstTodayKey()) : null;
  }
  function safeUrl(u) {
    return (typeof u === 'string' && /^https?:\/\//i.test(u.trim())) ? u.trim() : '';
  }
  function fetchJson(url) {
    return fetch(url + '?t=' + Date.now(), { cache: 'no-store' }).then(function (r) {
      if (!r.ok) throw new Error(url + ' HTTP ' + r.status);
      return r.json();
    });
  }

  // ---------- state ----------
  var allowed = null;       // Set<sourceId> — public_web=true
  var registry = null;
  var skillLabels = {};     // id -> label
  var skillIdsInData = [];
  var vm = [];              // 공개 투영 뷰모델만 보관
  var listed = [];          // 현재 필터 결과
  var shown = 0;
  var io = null;

  // ---------- helpers ----------
  function skillLabel(id) {
    return Object.prototype.hasOwnProperty.call(skillLabels, id) ? skillLabels[id] : id;
  }
  function sourceName(id) {
    return SHORT_SOURCE[id] || id;
  }
  function studyUrl(skillId) {
    return STUDY_DECK_URL + '?skills=' + encodeURIComponent(skillId);
  }

  // 공개 필드 화이트리스트 투영: 여기 없는 원본 필드(content_hash·extra·process·stack 등)는 화면으로 전달하지 않는다
  function toPublicView(it, idx) {
    if (!it || typeof it !== 'object') return null;
    if (!allowed || !allowed.has(it.source)) return null;
    var url = safeUrl(it.url);
    if (!url) return null;
    var rawSkills = Array.isArray(it.skills) ? it.skills : [];
    var sids = [];
    var seen = {};
    rawSkills.forEach(function (s) {
      if (typeof s === 'string' && s.trim() && !seen[s]) { seen[s] = 1; sids.push(s.trim()); }
    });
    var dType = it.deadline_type === 'FIXED' || it.deadline_type === 'ROLLING' ? it.deadline_type : 'UNKNOWN';
    var dDate = dType === 'FIXED' ? dateKey(it.deadline_now || it.deadline) : '';
    if (dType === 'FIXED' && !dDate) dType = 'UNKNOWN';
    var cat = (typeof it.category === 'string' && it.category !== '미분류') ? it.category : '';
    var region = (typeof it.region === 'string' && it.region.trim()) ? it.region.trim() : '미기재';
    var exp = (typeof it.exp_tier === 'string' && it.exp_tier.trim()) ? it.exp_tier.trim() : '미기재';
    var v = {
      i: idx,
      id: String(it.job_id || ''),
      company: String(it.company || '').trim() || '회사명 미기재',
      title: String(it.title || '').trim() || '공고명 미기재',
      category: cat,
      region: region,
      exp: exp,
      sids: sids,
      skills: sids.map(skillLabel),
      deadlineType: dType,
      deadlineDate: dDate,
      url: url,
      source: it.source,
      firstSeen: dateKey(it.first_seen)
    };
    v.dd = dType === 'FIXED' ? dday(dDate) : null;
    v.closed = v.dd !== null && v.dd < 0;
    v.hay = [v.company, v.title, v.category, v.region, v.exp, v.skills.join(' '), sourceName(v.source)].join(' ').toLowerCase();
    return v;
  }

  function deadlineBadge(v) {
    if (v.deadlineType === 'ROLLING') return { cls: 'roll', text: '상시 채용' };
    if (v.deadlineType !== 'FIXED' || v.dd === null) return { cls: '', text: '기한 미기재' };
    if (v.dd < 0) return { cls: 'closedb', text: '마감' };
    if (v.dd === 0) return { cls: 'urgent', text: '오늘 마감' };
    if (v.dd === 1) return { cls: 'urgent', text: '내일 마감' };
    if (v.dd <= 3) return { cls: 'soon', text: 'D-' + v.dd };
    return { cls: 'dd', text: 'D-' + v.dd };
  }
  function deadlineText(v) {
    if (v.deadlineType === 'ROLLING') return '상시 채용 (채용시까지)';
    if (v.deadlineType === 'FIXED' && v.deadlineDate) return v.deadlineDate + ' 마감';
    return '마감일 미기재';
  }

  // ---------- filters ----------
  function readParams() {
    var p = new URLSearchParams(location.search);
    $('q').value = p.get('q') || '';
    setVal('cat', p.get('cat'));
    setVal('region', p.get('region'));
    setVal('exp', p.get('exp'));
    setVal('skill', p.get('skill'));
    $('deadline').value = p.get('deadline') === 'all' ? 'all' : 'open';
    var s = p.get('sort');
    $('sort').value = (s === 'recent' || s === 'company') ? s : 'deadline';
  }
  function setVal(id, v) {
    var el = $(id);
    if (!el || !v) return;
    for (var i = 0; i < el.options.length; i++) {
      if (el.options[i].value === v) { el.value = v; return; }
    }
  }
  function writeParams() {
    var p = new URLSearchParams();
    var q = $('q').value.trim();
    if (q) p.set('q', q);
    if ($('cat').value) p.set('cat', $('cat').value);
    if ($('region').value) p.set('region', $('region').value);
    if ($('exp').value) p.set('exp', $('exp').value);
    if ($('skill').value) p.set('skill', $('skill').value);
    if ($('deadline').value === 'all') p.set('deadline', 'all');
    if ($('sort').value !== 'deadline') p.set('sort', $('sort').value);
    var qs = p.toString();
    history.replaceState(null, '', location.pathname + (qs ? '?' + qs : '') + location.hash);
  }

  function applyFilters() {
    var tokens = $('q').value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    var cat = $('cat').value;
    var region = $('region').value;
    var exp = $('exp').value;
    var skill = $('skill').value;
    var deadline = $('deadline').value;
    var sort = $('sort').value;

    var out = vm.filter(function (v) {
      if (deadline !== 'all' && v.closed) return false;
      if (cat && v.category !== cat) return false;
      if (region && v.region !== region) return false;
      if (exp && v.exp !== exp) return false;
      if (skill && v.sids.indexOf(skill) < 0) return false;
      for (var i = 0; i < tokens.length; i++) {
        if (v.hay.indexOf(tokens[i]) < 0) return false;
      }
      return true;
    });

    out.sort(function (a, b) {
      if (sort === 'company') {
        var c = a.company.localeCompare(b.company, 'ko');
        if (c) return c;
        return da(a) - da(b);
      }
      if (sort === 'recent') {
        var r = b.firstSeen.localeCompare(a.firstSeen);
        if (r) return r;
        return da(a) - da(b);
      }
      // deadline: 진행 중 마감 임박 → 상시 → 마감
      var ga = groupOf(a), gb = groupOf(b);
      if (ga !== gb) return ga - gb;
      if (ga === 0) return a.dd - b.dd;
      if (ga === 1) return b.firstSeen.localeCompare(a.firstSeen);
      return b.dd - a.dd;
    });
    return out;
  }
  function groupOf(v) {
    if (v.closed) return 2;
    if (v.deadlineType === 'FIXED' && v.dd !== null) return 0;
    return 1;
  }
  function da(v) {
    if (v.deadlineType === 'FIXED' && v.dd !== null) return v.closed ? 1e6 - v.dd : v.dd;
    return 5000;
  }

  // ---------- render ----------
  function cardHtml(v) {
    var b = deadlineBadge(v);
    var skHtml = '';
    if (v.sids.length) {
      var m = 8;
      skHtml = '<div class="skls">' + v.sids.slice(0, m).map(function (sid, idx) {
        var lb = v.skills[idx];
        return '<a class="skl link" href="' + esc(studyUrl(sid)) + '" target="_blank" rel="noopener noreferrer" title="Study Deck에서 ' + esc(lb) + ' 공부하기">' + esc(lb) + ' ↗</a>';
      }).join('') + (v.sids.length > m ? '<span class="skl more" title="' + esc(v.skills.slice(m).join(', ')) + '">+' + (v.sids.length - m) + '</span>' : '') + '</div>';
    }
    var u = esc(v.url);
    return '<article class="card' + (v.closed ? ' closed' : '') + '" id="c' + v.i + '">' +
      '<div class="top"><span class="b ' + b.cls + '">' + esc(b.text) + '</span>' +
      (v.category ? '<span class="b cat">' + esc(v.category) + '</span>' : '') + '</div>' +
      '<div class="co">' + esc(v.company) + '</div>' +
      '<div class="ti"><a href="' + u + '" target="_blank" rel="noopener noreferrer">' + esc(v.title) + '<span class="ext">↗</span></a></div>' +
      '<dl>' +
      '<dt>지역</dt><dd>' + esc(v.region === '미기재' ? '미기재' : v.region) + '</dd>' +
      '<dt>경력</dt><dd>' + esc(v.exp) + '</dd>' +
      '<dt>마감</dt><dd>' + esc(deadlineText(v)) + '</dd>' +
      '</dl>' + skHtml +
      '<div class="actions"><span class="src">출처 · ' + esc(sourceName(v.source)) + '</span>' +
      '<a class="go" href="' + u + '" target="_blank" rel="noopener noreferrer">원문 보기 ↗</a></div>' +
      '</article>';
  }

  function render(resetScroll) {
    if (resetScroll) shown = 0;
    listed = applyFilters();
    var listEl = $('list');
    var sentinel = $('sentinel');
    if (io) io.disconnect();

    $('count').textContent = '공고 ' + listed.length + '건' + (listed.length !== vm.length ? ' / 전체 ' + vm.length + '건' : '');
    writeParams();

    if (!listed.length) {
      listEl.innerHTML = '<div class="empty"><b>조건에 맞는 공고가 없어요</b>검색어나 필터를 바꿔 보세요.</div>';
      sentinel.hidden = true;
      return;
    }
    listEl.innerHTML = '';
    shown = 0;
    more(PAGE);
  }

  function more(n) {
    var listEl = $('list');
    var sentinel = $('sentinel');
    var end = Math.min(listed.length, shown + (n || PAGE));
    if (end <= shown) { sentinel.hidden = true; return; }
    var html = '';
    for (var i = shown; i < end; i++) html += cardHtml(listed[i]);
    listEl.insertAdjacentHTML('beforeend', html);
    shown = end;
    if (shown >= listed.length) {
      sentinel.hidden = true;
      if (io) io.disconnect();
    } else {
      sentinel.hidden = false;
      sentinel.textContent = '더 보기 (' + (listed.length - shown) + '건 남음)';
      if (io) io.observe(sentinel);
    }
  }

  function buildFacets() {
    var catCount = {}, regCount = {}, expCount = {}, skCount = {};
    vm.forEach(function (v) {
      if (v.category) catCount[v.category] = (catCount[v.category] || 0) + 1;
      regCount[v.region] = (regCount[v.region] || 0) + 1;
      expCount[v.exp] = (expCount[v.exp] || 0) + 1;
      v.sids.forEach(function (s) { skCount[s] = (skCount[s] || 0) + 1; });
    });

    function fillSelect(id, entries, allLabel) {
      var el = $(id);
      el.innerHTML = '<option value="">' + esc(allLabel) + '</option>';
      entries.forEach(function (e) {
        var o = document.createElement('option');
        o.value = e.value;
        o.textContent = e.label;
        el.appendChild(o);
      });
    }

    var cats = Object.keys(catCount).sort(function (a, b) { return catCount[b] - catCount[a] || a.localeCompare(b, 'ko'); });
    fillSelect('cat', cats.map(function (c) { return { value: c, label: c }; }), '전체 직무');

    var regs = Object.keys(regCount).filter(function (r) { return r !== '미기재'; })
      .sort(function (a, b) { return regCount[b] - regCount[a] || a.localeCompare(b, 'ko'); });
    var regEntries = regs.map(function (r) { return { value: r, label: r }; });
    if (regCount['미기재']) regEntries.push({ value: '미기재', label: '지역 미기재' });
    fillSelect('region', regEntries, '전체 지역');

    var exps = Object.keys(expCount).sort(function (a, b) {
      var ia = EXP_ORDER.indexOf(a), ib = EXP_ORDER.indexOf(b);
      ia = ia < 0 ? 99 : ia; ib = ib < 0 ? 99 : ib;
      return ia - ib || a.localeCompare(b, 'ko');
    });
    fillSelect('exp', exps.map(function (e) { return { value: e, label: e }; }), '전체 경력');

    skillIdsInData = Object.keys(skCount).sort(function (a, b) { return skCount[b] - skCount[a] || skillLabel(a).localeCompare(skillLabel(b), 'ko'); });
    fillSelect('skill', skillIdsInData.map(function (s) { return { value: s, label: skillLabel(s) }; }), '전체 기술 스택');

    var chipWrap = $('chips');
    var top = skillIdsInData.slice(0, 12);
    if (!top.length) { chipWrap.hidden = true; }
    else {
      chipWrap.hidden = false;
      chipWrap.innerHTML = top.map(function (s) {
        return '<button type="button" class="chip" data-skill="' + esc(s) + '" aria-pressed="false">' +
          esc(skillLabel(s)) + '<small>' + skCount[s] + '</small></button>';
      }).join('');
    }
    syncChips();
  }
  function syncChips() {
    var cur = $('skill').value;
    Array.prototype.forEach.call(document.querySelectorAll('#chips .chip'), function (c) {
      var on = c.getAttribute('data-skill') === cur;
      c.classList.toggle('on', on);
      c.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  }

  function renderPolicy() {
    if (!registry) return;
    var srcs = Array.isArray(registry.sources) ? registry.sources : [];
    var inOn = srcs.filter(function (s) { return s.public_web === true; });
    var off = srcs.filter(function (s) { return s.public_web !== true; });
    function rows(list, prefix) {
      return list.map(function (s) {
        return '<div class="psrc"><span class="tag">' + prefix + '</span><div><b>' + esc(s.name || s.id) + '</b>' +
          '<span class="reason">' + esc(s.public_web_basis || '') + '</span></div></div>';
      }).join('');
    }
    $('policy-in').innerHTML = rows(inOn, '공개 노출');
    $('policy-out').innerHTML = rows(off, '공개 제외') + (function () {
      var ex = Array.isArray(registry.excluded_sources) ? registry.excluded_sources : [];
      if (!ex.length) return '';
      return '<div class="psrc"><span class="tag">수집 제외</span><div>' + ex.map(function (e) {
        return '<div><b style="display:inline;font-size:1em">' + esc(e.name) + '</b> <span class="reason">— ' + esc(e.reason) + '</span></div>';
      }).join('') + '</div></div>';
    })();
    var pol = registry.public_web_policy || {};
    $('policy-reviewed').textContent = '약관·robots 확인일 ' + (pol.reviewed_at || registry.version || '-') + ' · 정책은 바뀔 수 있어 정기적으로 재검토합니다.';

    var names = inOn.filter(function (s) { return allowed.has(s.id); }).map(function (s) { return sourceName(s.id); });
    $('sourceinfo').textContent = '노출 소스: ' + (names.length ? names.join(', ') : '없음');
  }

  function showFreshness(asOfIso) {
    var el = $('freshness');
    if (!asOfIso) { el.hidden = true; return; }
    var t = new Date(asOfIso);
    if (isNaN(t.getTime())) { el.hidden = true; return; }
    var h = (Date.now() - t.getTime()) / 36e5;
    if (h <= 48) { el.hidden = true; return; }
    var age = h >= 96 ? Math.round(h / 24) + '일' : Math.round(h) + '시간';
    el.className = 'freshness stale';
    el.innerHTML = '<span class="ficon" aria-hidden="true">⏱</span><div class="fbody"><b>수집 정보가 ' + age + ' 지났어요</b>' +
      '<span>마지막 수집 ' + esc(t.toLocaleString('ko-KR', { timeZone: 'Asia/Seoul' })) + ' (KST) · 마감·공고 상태가 바뀌었을 수 있어요.</span></div>';
    el.hidden = false;
  }

  function setStats() {
    var open = vm.filter(function (v) { return !v.closed; });
    var week = open.filter(function (v) { return v.deadlineType === 'FIXED' && v.dd !== null && v.dd <= 7; });
    $('stat-total').textContent = vm.length;
    $('stat-open').textContent = open.length;
    $('stat-week').textContent = week.length;
  }

  // ---------- init ----------
  function init() {
    io = ('IntersectionObserver' in window) ? new IntersectionObserver(function (es) {
      if (es.some(function (e) { return e.isIntersecting; })) more();
    }, { rootMargin: '600px' }) : null;

    Promise.all([
      fetchJson(REGISTRY_URL).catch(function () { return null; }),
      fetchJson(SKILLS_URL).catch(function () { return null; }),
      fetchJson(DATA_URL).catch(function () { return null; })
    ]).then(function (res) {
      registry = res[0];
      var sk = res[1];
      var data = res[2];

      if (sk && Array.isArray(sk.tags)) {
        sk.tags.forEach(function (t) { if (t && t.id) skillLabels[t.id] = t.label || t.id; });
      }

      // fail-closed: 공개 기준(레지스트리)을 불러오지 못하면 아무 공고도 렌더링하지 않는다
      if (!registry || !Array.isArray(registry.sources)) {
        $('updated').textContent = '공개 기준을 불러오지 못했습니다.';
        $('list').innerHTML = '<div class="empty"><b>공고를 표시할 수 없어요</b>공개 기준(source-registry.json)을 불러오지 못해 공고를 표시하지 않습니다. 잠시 후 다시 시도해 주세요.</div>';
        return;
      }
      allowed = new Set(registry.sources.filter(function (s) { return s.public_web === true; }).map(function (s) { return s.id; }));

      if (!data || !Array.isArray(data.items)) {
        $('updated').textContent = '공고 데이터를 불러오지 못했습니다.';
        $('list').innerHTML = '<div class="empty"><b>공고 데이터를 불러오지 못했어요</b>잠시 후 다시 시도해 주세요.</div>';
        return;
      }

      // 공개 허용 소스만 투영
      vm = data.items.map(toPublicView).filter(Boolean);

      var asOf = data.as_of || data.generated_at;
      if (asOf) {
        var d = new Date(asOf);
        $('updated').textContent = '마지막 수집 ' + (isNaN(d.getTime()) ? asOf : d.toLocaleString('ko-KR', { timeZone: 'Asia/Seoul' }) + ' (KST)');
      } else {
        $('updated').textContent = '마지막 수집 시각 미상';
      }
      showFreshness(asOf);
      renderPolicy();
      buildFacets();
      readParams();
      setStats();
      syncChips();

      if (!vm.length) {
        $('list').innerHTML = '<div class="empty"><b>지금은 공개 가능한 공고가 없어요</b>약관상 공개 재배포가 확인된 소스에서 수집된 공고만 표시합니다. 새 수집 결과가 반영되면 여기에 나타납니다.</div>';
        return;
      }
      render(true);
    });

    // events
    var debounce;
    $('q').addEventListener('input', function () {
      clearTimeout(debounce);
      debounce = setTimeout(function () { render(true); }, 180);
    });
    ['cat', 'region', 'exp', 'skill', 'deadline', 'sort'].forEach(function (id) {
      $(id).addEventListener('change', function () {
        if (id === 'skill') syncChips();
        render(true);
      });
    });
    $('chips').addEventListener('click', function (e) {
      var b = e.target.closest ? e.target.closest('.chip') : null;
      if (!b) return;
      var s = b.getAttribute('data-skill');
      $('skill').value = ($('skill').value === s) ? '' : s;
      syncChips();
      render(true);
    });
    $('reset').addEventListener('click', function () {
      $('q').value = '';
      ['cat', 'region', 'exp', 'skill'].forEach(function (id) { $(id).value = ''; });
      $('deadline').value = 'open';
      $('sort').value = 'deadline';
      syncChips();
      render(true);
    });
    $('sentinel').addEventListener('click', function () { more(); });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
