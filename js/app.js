/* =========================================================
   中医术语查询 · 页面脚本（第一版）
   功能范围：
     1. 搜索框：支持 中文简体 / 繁体 / 拼音（带不带声调都行）/ 英文，
        完全匹配排最前，其次开头匹配，再次包含匹配；
     2. 每条结果一张卡片，分行显示 WHO / PMPH / WFCMS 三个来源的译名，
        没有记录的来源显示「本数据无记录」；
     3. 页脚数据出处写在 index.html 里。
   安全约定：所有来自数据的文字一律用 textContent 写入，绝不拼 innerHTML。
   ========================================================= */
(function () {
  'use strict';

  var EMPTY_TEXT = '本数据无记录'; // 空值统一显示文案
  var PAGE_SIZE = 30;              // 每次最多渲染多少张卡片（分批显示，避免一次塞太多）

  var data = window.TCM_DATA;
  var form = document.getElementById('search-form');
  var input = document.getElementById('q');
  var statusEl = document.getElementById('status');
  var resultsEl = document.getElementById('results');
  var moreBtn = document.getElementById('more');

  // 数据文件没加载成功时，明确提示，不假装能用
  if (!data || !Array.isArray(data.terms)) {
    statusEl.textContent = '数据文件没有加载成功，请确认 data/terms.js 与 index.html 的位置没有被改动。';
    return;
  }

  // 三个来源的名称（由生成脚本从数据元信息里带出）
  var SOURCE_LABELS = (data.meta && Array.isArray(data.meta.englishSources) && data.meta.englishSources.length === 3)
    ? data.meta.englishSources
    : ['WHO', 'PMPH', 'WFCMS'];

  /* ---------------- 文本归一化工具 ---------------- */

  // 通用归一化：转小写、压缩连续空白、去首尾空白
  function normText(s) {
    return String(s == null ? '' : s).toLowerCase().replace(/\s+/g, ' ').trim();
  }

  // 拼音归一化：去掉声调符号（如 ǎ→a）、去掉空格和标点、v 当 ü 用（lv 可查 lǜ）
  function normPin(s) {
    var d = String(s == null ? '' : s).normalize('NFD').replace(/[\u0300-\u036f]/g, '');
    d = d.toLowerCase().replace(/v/g, 'u');
    return d.replace(/[^a-z]/g, '');
  }

  // 按分号拆成多义词/多译法（数据里一个条目可能用分号并列多个写法）
  function splitParts(s, fn) {
    return String(s == null ? '' : s)
      .split(';')
      .map(function (x) { return fn(x); })
      .filter(function (x) { return x.length > 0; });
  }

  /* ---------------- 预先整理一份检索用的索引 ---------------- */
  var items = data.terms.map(function (t, seq) {
    var enAll = [t.EnglishName_1, t.EnglishName_2, t.EnglishName_3]
      .map(normText)
      .filter(function (x) { return x.length > 0; });
    return {
      t: t,                                    // 原始记录（显示用）
      seq: seq,                                // 原始顺序（按 id 升序），同档位内按此排
      simpParts: splitParts(t.SimplifiedName, normText),
      tradParts: splitParts(t.TraditionalName, normText),
      pinParts: splitParts(t.PinyinName, normPin),
      enParts: splitParts([t.EnglishName_1, t.EnglishName_2, t.EnglishName_3].join(';'), normText),
      simpAll: normText(t.SimplifiedName),
      tradAll: normText(t.TraditionalName),
      pinAll: normPin(t.PinyinName),
      enAll: enAll
    };
  });

  /* ---------------- 匹配规则 ---------------- */
  // 返回匹配档位：0 完全匹配 / 1 开头匹配 / 2 包含匹配 / -1 不匹配
  function matchTier(item, qText, qPin) {
    var i;

    // 0 完全匹配：某个字段的某个分项与查询完全相同
    if (qText) {
      if (item.simpParts.indexOf(qText) !== -1) return 0;
      if (item.tradParts.indexOf(qText) !== -1) return 0;
      if (item.enParts.indexOf(qText) !== -1) return 0;
    }
    if (qPin && item.pinParts.indexOf(qPin) !== -1) return 0;

    // 1 开头匹配
    if (qText) {
      if (item.simpAll.indexOf(qText) === 0) return 1;
      if (item.tradAll.indexOf(qText) === 0) return 1;
      for (i = 0; i < item.enAll.length; i++) {
        if (item.enAll[i].indexOf(qText) === 0) return 1;
      }
    }
    if (qPin && item.pinAll.indexOf(qPin) === 0) return 1;

    // 2 包含匹配
    if (qText) {
      if (item.simpAll.indexOf(qText) !== -1) return 2;
      if (item.tradAll.indexOf(qText) !== -1) return 2;
      for (i = 0; i < item.enAll.length; i++) {
        if (item.enAll[i].indexOf(qText) !== -1) return 2;
      }
    }
    if (qPin && item.pinAll.indexOf(qPin) !== -1) return 2;

    return -1;
  }

  /* ---------------- 结果状态 ---------------- */
  var current = [];  // 当前结果（已按档位、原序排好）
  var shown = 0;     // 已渲染的卡片数

  function showHint() {
    current = [];
    shown = 0;
    resultsEl.textContent = '';
    moreBtn.hidden = true;
    statusEl.textContent = '共 ' + data.terms.length + ' 条术语。输入中文、繁体、拼音或英文开始查询。';
  }

  function runSearch() {
    var raw = input.value;
    var qText = normText(raw);
    var qPin = normPin(raw);

    if (!qText && !qPin) {
      showHint();
      return;
    }

    var hits = [];
    var i, tier;
    for (i = 0; i < items.length; i++) {
      tier = matchTier(items[i], qText, qPin);
      if (tier !== -1) hits.push({ item: items[i], tier: tier });
    }

    // 完全匹配在前，其次开头匹配，最后包含匹配；同档位按数据原顺序（id 升序）
    hits.sort(function (a, b) {
      return a.tier - b.tier || a.item.seq - b.item.seq;
    });

    current = hits.map(function (h) { return h.item.t; });
    shown = 0;
    resultsEl.textContent = '';
    moreBtn.hidden = true;

    if (current.length === 0) {
      statusEl.textContent = '没有找到与「' + raw.trim() + '」相关的术语。可以换个写法，或只输入词语的一部分再试。';
      return;
    }

    statusEl.textContent = '共找到 ' + current.length + ' 条与「' + raw.trim() + '」相关的结果（完全匹配排在最前）。';
    renderMore();
  }

  /* ---------------- 卡片渲染（全部用 textContent） ---------------- */

  // 普通一行：左标签、右内容；空值显示「本数据无记录」
  function addRow(dl, label, value) {
    var dt = document.createElement('dt');
    dt.textContent = label;
    var dd = document.createElement('dd');
    if (value) {
      dd.textContent = value;
    } else {
      dd.textContent = EMPTY_TEXT;
      dd.className = 'empty';
    }
    dl.appendChild(dt);
    dl.appendChild(dd);
  }

  // 来源译文一行：标签加粗、内容单独成行
  function addSourceRow(dl, label, value) {
    var dt = document.createElement('dt');
    dt.className = 'src-label';
    dt.textContent = label;
    var dd = document.createElement('dd');
    if (value) {
      dd.className = 'src-value';
      dd.textContent = value;
    } else {
      dd.className = 'empty';
      dd.textContent = EMPTY_TEXT;
    }
    dl.appendChild(dt);
    dl.appendChild(dd);
  }

  function buildCard(t) {
    var card = document.createElement('article');
    card.className = 'card';

    var h = document.createElement('h2');
    h.className = 'card-term';
    h.textContent = t.SimplifiedName;
    card.appendChild(h);

    var dl = document.createElement('dl');
    dl.className = 'rows';
    addRow(dl, '繁体', t.TraditionalName);
    addRow(dl, '拼音', t.PinyinName);
    addRow(dl, '分类', t.CategoryName);
    addSourceRow(dl, SOURCE_LABELS[0], t.EnglishName_1);
    addSourceRow(dl, SOURCE_LABELS[1], t.EnglishName_2);
    addSourceRow(dl, SOURCE_LABELS[2], t.EnglishName_3);
    card.appendChild(dl);

    // 英文释义放在折叠区，避免长释义把卡片撑得很长
    var det = document.createElement('details');
    det.className = 'def';
    var sum = document.createElement('summary');
    sum.textContent = '英文释义';
    det.appendChild(sum);
    var p = document.createElement('p');
    if (t.EnglishInterpretation) {
      p.textContent = t.EnglishInterpretation;
    } else {
      p.textContent = EMPTY_TEXT;
      p.className = 'empty';
    }
    det.appendChild(p);
    card.appendChild(det);

    return card;
  }

  function renderMore() {
    var end = Math.min(shown + PAGE_SIZE, current.length);
    var frag = document.createDocumentFragment();
    for (var i = shown; i < end; i++) {
      frag.appendChild(buildCard(current[i]));
    }
    resultsEl.appendChild(frag);
    shown = end;

    if (shown < current.length) {
      moreBtn.hidden = false;
      moreBtn.textContent = '显示更多（已显示 ' + shown + ' / ' + current.length + '）';
    } else {
      moreBtn.hidden = true;
    }
  }

  /* ---------------- 事件绑定 ---------------- */
  var timer = null;
  var composing = false; // 中文输入法正在拼写时不急着查

  function scheduleSearch() {
    if (timer) clearTimeout(timer);
    timer = setTimeout(runSearch, 120);
  }

  form.addEventListener('submit', function (e) {
    e.preventDefault(); // 不刷新页面，不把输入拼进网址
    if (timer) clearTimeout(timer);
    runSearch();
  });

  input.addEventListener('compositionstart', function () { composing = true; });
  input.addEventListener('compositionend', function () { composing = false; scheduleSearch(); });

  input.addEventListener('input', function () {
    if (composing) return;
    scheduleSearch();
  });

  moreBtn.addEventListener('click', renderMore);

  // 首次打开：显示提示，不自动列出全部条目
  showHint();
})();
