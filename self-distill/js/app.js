(() => {
  'use strict';

  /* ---------- 工具 ---------- */
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const uid = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
  const len = (s) => [...String(s || '')].length;
  const firstChar = (s) => [...String(s || '?').trim()][0] || '?';
  const shuffle = (a) => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
  const fmtTime = (ts) => (ts ? new Date(ts).toLocaleString('zh-CN', { hour12: false }) : '');
  const today = () => { const d = new Date(); return `${d.getFullYear()}${String(d.getMonth() + 1).padStart(2, '0')}${String(d.getDate()).padStart(2, '0')}`; };

  let toastTimer = null;
  function toast(msg, ms = 2800) {
    const t = $('#toast');
    t.textContent = msg;
    t.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.remove('show'), ms);
  }

  async function download(name, text, type = 'text/plain') {
    if (IN_CLAUDE) {
      const dl = await Cap('downloads');
      if (!dl) { toast('这里不能下载文件，可以用「复制」按钮'); return; }
      try {
        await dl.save({ filename: name, data: text });
      } catch (e) {
        if (e?.code === 'host_unavailable') toast('这个 App 里不能保存文件，请用浏览器打开 claude.ai 再导出', 6000);
        else if (e?.code !== 'declined') toast('导出失败：' + (e?.message || e?.code || e));
      }
      return;
    }
    const url = URL.createObjectURL(new Blob([text], { type: type + ';charset=utf-8' }));
    const a = document.createElement('a');
    a.href = url;
    a.download = name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  }

  function ask(msg, yes = '确定') {
    return new Promise((resolve) => {
      const m = $('#modal');
      $('#modalMsg').textContent = msg;
      $('#modalYes').textContent = yes;
      m.classList.remove('hidden');
      const done = (v) => { m.classList.add('hidden'); $('#modalYes').onclick = null; $('#modalNo').onclick = null; resolve(v); };
      $('#modalYes').onclick = () => done(true);
      $('#modalNo').onclick = () => done(false);
      $('#modalNo').focus();
    });
  }

  async function copy(text) {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      const ta = document.createElement('textarea');
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      ta.remove();
    }
    toast('已复制');
  }

  function autosize(ta, max = 480) {
    const fit = () => { ta.style.height = 'auto'; ta.style.height = Math.min(ta.scrollHeight + 4, max) + 'px'; };
    ta.addEventListener('input', fit);
    fit();
  }

  /* ---------- 状态 ---------- */
  const DEFAULT_SETTINGS = { provider: 'deepseek', per: {}, remember: false, useProxy: false, proxyUrl: '', temperature: 0.8, maxOut: 8192, chunkChars: 60000, exampleK: 40 };
  const fresh = () => ({
    v: 1, name: '', tier: 1, target2: 500, target3: 0,
    answers: [], skipped: [], gen: [], order2: null,
    persona: '', personaAt: 0, personaModel: '',
    chat: [], relation: '好朋友', customRelation: '',
    talk: null, talkTopics: [], talkProfile: '', talkWho: '随机',
    test: { rounds: 0, fooled: 0 },
    settings: { ...DEFAULT_SETTINGS, per: {} },
  });
  let S = fresh();

  let saveTimer = null;
  function save() { clearTimeout(saveTimer); saveTimer = setTimeout(persist, 250); }
  async function persist() {
    const copyS = { ...S, settings: { ...S.settings, per: {} } };
    const keys = {};
    for (const [p, v] of Object.entries(S.settings.per)) {
      copyS.settings.per[p] = { ...v };
      if (!S.settings.remember) { keys[p] = v.key || ''; copyS.settings.per[p].key = ''; }
    }
    try { sessionStorage.setItem('sd-keys', JSON.stringify(S.settings.remember ? {} : keys)); } catch { /* ignore */ }
    try { await Store.set('state', copyS); } catch (e) { toast('保存失败：' + (e?.message || e), 6000); }
  }

  async function load() {
    const saved = await Store.get('state');
    if (saved && saved.v) {
      const base = fresh();
      S = { ...base, ...saved, test: { ...base.test, ...(saved.test || {}) }, settings: { ...DEFAULT_SETTINGS, ...(saved.settings || {}) } };
      S.settings.per = S.settings.per || {};
    }
    try {
      const keys = JSON.parse(sessionStorage.getItem('sd-keys') || '{}');
      for (const [p, k] of Object.entries(keys)) {
        if (!k) continue;
        S.settings.per[p] = S.settings.per[p] || {};
        if (!S.settings.per[p].key) S.settings.per[p].key = k;
      }
    } catch { /* ignore */ }
    if (IN_CLAUDE) S.settings.provider = 'claudeai';
    else if (S.settings.provider === 'claudeai') S.settings.provider = 'deepseek';
    ensureOrder2();
  }

  /* 当前生效的接口配置 */
  function cfg() {
    const p = PROVIDERS[S.settings.provider] ? S.settings.provider : 'custom';
    const per = S.settings.per[p] || {};
    return {
      provider: p,
      base: per.base || PROVIDERS[p].base,
      key: (per.key || '').trim(),
      model: (per.model ?? PROVIDERS[p].models[0] ?? '').trim(),
      useProxy: !!S.settings.useProxy,
      proxyUrl: S.settings.proxyUrl || '/proxy',
      temperature: Number(S.settings.temperature),
      maxOut: Number(S.settings.maxOut) || 8192,
    };
  }
  function perOf(p) { return (S.settings.per[p] = S.settings.per[p] || {}); }
  function apiReady() {
    const c = cfg();
    if (c.provider === 'claudeai') return IN_CLAUDE;
    return !!(c.model && c.base && (c.key || PROVIDERS[c.provider].noKey || c.provider === 'custom'));
  }
  function needApi() {
    if (apiReady()) return false;
    toast(IN_CLAUDE ? '先在「设置」里选择模型' : '先在「设置」里填好 API Key 和模型');
    setTimeout(() => { location.hash = '#setup'; }, 600);
    return true;
  }

  /* ---------- 题目队列 ---------- */
  function interleave(qs) {
    const groups = {};
    for (const q of qs) (groups[q.id.split('-')[1]] ||= []).push(q);
    const lists = Object.values(groups).map((l) => shuffle([...l]));
    const out = [];
    let total = qs.length;
    while (total > 0) {
      let r = Math.random() * total;
      const l = lists.find((x) => (r -= x.length) < 0) || lists.find((x) => x.length);
      out.push(l.shift());
      total--;
    }
    return out;
  }

  function ensureOrder2() {
    const valid = new Set(QBANK.T2.map((q) => q.id));
    S.order2 = (Array.isArray(S.order2) ? S.order2 : []).filter((id) => valid.has(id));
    const have = new Set(S.order2);
    const missing = QBANK.T2.filter((q) => !have.has(q.id));
    if (missing.length) S.order2.push(...interleave(missing).map((q) => q.id));
  }

  const isQA = (a) => a.cat !== 'free' && a.cat !== 'import';
  const qaCount = () => S.answers.filter(isQA).length;
  const answeredIds = () => new Set(S.answers.map((a) => a.qid));
  const lastQA = () => [...S.answers].reverse().find((a) => isQA(a) && a.type !== 'talk');
  const talkCount = () => S.answers.filter((a) => a.type === 'talk').length;

  function pool() {
    if (S.tier === 1) return QBANK.T1;
    return [...QBANK.T1, ...S.order2.map((id) => QBANK.byId.get(id)), ...S.gen];
  }
  function nextQ() {
    const done = answeredIds();
    const sk = new Set(S.skipped);
    return pool().find((q) => q && !done.has(q.id) && !sk.has(q.id)) || null;
  }
  function target() { return S.tier === 1 ? QBANK.T1.length : S.tier === 2 ? S.target2 : (S.target3 || Infinity); }
  function progress() { return { n: qaCount(), t: target() }; }
  const TIER_NAMES = { 1: '一档 · 浅尝', 2: '二档 · 深潜', 3: '三档 · 无界' };

  /* ---------- 首页 ---------- */
  function renderHome() {
    const qa = qaCount();
    const chars = S.answers.reduce((s, a) => s + len(a.answer), 0);
    const extra = S.answers.length - qa;
    $('#heroStats').innerHTML = [
      [qa, '条回答'],
      [chars.toLocaleString(), '字语料'],
      [extra, '篇书写/导入'],
      [S.persona ? '已生成' : '未生成', '人格说明书'],
    ].map(([b, s]) => `<div><b>${esc(b)}</b><span>${esc(s)}</span></div>`).join('');
    $('#heroGo').textContent = apiReady() ? (qa ? '接着聊' : '开始聊天') : (qa ? '继续答题' : '开始答题');
    $('#storeNote').textContent = Store.mode() === 'cloud'
      ? '你的数据保存在自己的 claude.ai 账号里（只有你能看到），换手机或电脑打开这个页面都还在。模型用的是你自己的 Claude，不需要 API Key。'
      : '你的数据保存在这台设备的浏览器里。手机浏览器长期不打开可能会清掉数据，建议把页面添加到主屏幕，并定期在「语料」页导出备份。';
    $('#apiBtn').textContent = IN_CLAUDE ? '选择模型' : '配置 API';

    const p = progress();
    const ratio = Number.isFinite(p.t) ? Math.min(1, p.n / p.t) : Math.min(1, p.n / 1000);
    const level = 245 - Math.max(0.05, ratio) * 145;
    $('#liqRect').setAttribute('y', level);
    $('#liqTop').setAttribute('cy', level);
    $('#flaskPct').textContent = Number.isFinite(p.t) ? `${Math.round(ratio * 100)}%` : `${p.n}`;
    $('#flaskPct').setAttribute('y', 182);

    const tiers = [
      { lv: 1, name: '浅尝', num: QBANK.T1.length, unit: '条', desc: '大约 15 分钟。和 AI 扮演的朋友、家人随便聊几句，或者答几道题，先抓住你说话的基本样子。' },
      { lv: 2, name: '深潜', num: S.target2, unit: '条', desc: `300 到 1000 条自选。朋友、家人、同事、暧昧对象、陌生人轮流来找你聊天；不想聊也可以答内置的 ${QBANK.T1.length + QBANK.T2.length} 道题，答完了模型接着追问。` },
      { lv: 3, name: '无界', num: S.target3 || '∞', unit: S.target3 ? '条' : '', desc: '不设上限，目标你自己定。可以一直聊下去，也能自由书写、导入真实的聊天记录。语料越多，分身越像你。' },
    ];
    $('#tiers').innerHTML = tiers.map((t) => `
      <div class="tier ${S.tier === t.lv ? 'current' : ''}">
        ${S.tier === t.lv ? '<span class="badge">当前</span>' : ''}
        <span class="lv">${['一', '二', '三'][t.lv - 1]}档</span>
        <h3>${t.name}</h3>
        <div class="num" id="tnum${t.lv}">${esc(t.num)}<small>${t.unit}</small></div>
        <p>${esc(t.desc)}</p>
        ${t.lv === 2 ? `<div class="ctl"><input type="range" id="t2Range" min="300" max="1000" step="50" value="${S.target2}" aria-label="二档目标题数"><output id="t2Out">${S.target2}</output></div>` : ''}
        ${t.lv === 3 ? `<div class="ctl"><label for="t3Inp">目标</label><input class="inp small" id="t3Inp" type="number" min="0" step="50" value="${S.target3 || ''}" placeholder="不设上限" style="flex:1"></div>` : ''}
        <button class="btn ${S.tier === t.lv ? '' : 'ghost'}" data-tier="${t.lv}" type="button">${S.tier === t.lv ? '继续' : '选这一档'}</button>
      </div>`).join('');
  }

  function bindHome() {
    $('#tiers').addEventListener('click', (e) => {
      const b = e.target.closest('[data-tier]');
      if (!b) return;
      const lv = Number(b.dataset.tier);
      if (lv !== S.tier) { S.tier = lv; cur = null; genErr = ''; save(); toast(`已切换到${TIER_NAMES[lv]}，之前的回答都保留`); }
      pane = null;
      location.hash = '#collect';
    });
    $('#tiers').addEventListener('input', (e) => {
      if (e.target.id === 't2Range') {
        S.target2 = Number(e.target.value);
        $('#t2Out').textContent = S.target2;
        $('#tnum2').innerHTML = `${S.target2}<small>条</small>`;
        save();
      } else if (e.target.id === 't3Inp') {
        S.target3 = Math.max(0, Math.floor(Number(e.target.value) || 0));
        $('#tnum3').innerHTML = S.target3 ? `${S.target3}<small>条</small>` : '∞';
        save();
      }
    });
  }

  /* ---------- 答题 ---------- */
  let cur = null; // { q, shownAt, editing }
  let genBusy = false;
  let genErr = '';
  let pane = null; // 第一次进来：能用模型就先聊天，否则答题

  function renderProgress() {
    const p = progress();
    $('#tierPill').textContent = TIER_NAMES[S.tier];
    const t = Number.isFinite(p.t) ? p.t : '∞';
    const parts = [talkCount() && `聊天 ${talkCount()}`, S.answers.some((a) => a.gen) && `AI 追问 ${S.answers.filter((a) => a.gen).length}`].filter(Boolean);
    $('#progText').textContent = `${p.n} / ${t}${parts.length ? `（${parts.join(' · ')}）` : ''}`;
    const ratio = Number.isFinite(p.t) ? Math.min(1, p.n / p.t) : Math.min(1, p.n / 1000);
    $('#progBar').style.width = (ratio * 100).toFixed(1) + '%';
  }

  function renderCollect() {
    if (!pane) pane = apiReady() ? 'talk' : 'qa';
    renderProgress();
    $$('.tab').forEach((t) => t.classList.toggle('active', t.dataset.pane === pane));
    $$('.pane').forEach((p) => p.classList.toggle('hidden', p.id !== 'pane-' + pane));
    if (pane === 'talk') return renderTalk();
    if (pane === 'free') return renderFree();
    if (pane === 'import') return;
    if (cur && cur.editing) return drawQ();
    const p = progress();
    if (p.n >= p.t) return drawDone();
    const q = nextQ();
    if (q) {
      if (!cur || cur.q.id !== q.id) cur = { q, shownAt: Date.now(), editing: null };
      return drawQ();
    }
    if (S.tier === 1) return drawDone();
    return drawNeedGen();
  }

  function qBody(q) {
    if (q.type === 'reply') {
      return `<div class="sim"><div class="from">${esc(q.from)}</div><div class="msg"><span class="avatar">${esc(firstChar(q.from))}</span><div class="bubble">${esc(q.text)}</div></div></div>
        <div class="qhint">${esc(q.from)}给你发来这条消息。直接打出你真的会发出去的回复，可以用空行隔开表示连发几条。</div>`;
    }
    if (q.type === 'rewrite') return `<div class="qtext">这句话，换成你会怎么说？</div><div class="quote">${esc(q.text)}</div>`;
    return `<div class="qtext">${esc(q.text)}</div>`;
  }

  function drawQ() {
    const { q, editing } = cur;
    const prev = editing ? S.answers.find((a) => a.id === editing) : null;
    $('#qCard').innerHTML = `<div class="card">
      <div class="qmeta"><span class="chip">${esc(QBANK.CATS[q.cat]?.name || q.cat)}</span>${q.gen ? '<span class="chip hot">AI 追问</span>' : ''}${editing ? '<span class="chip hot">正在修改上一题</span>' : ''}</div>
      ${qBody(q)}
      <textarea id="ans" class="inp" rows="3" placeholder="${q.type === 'reply' ? '回复' + esc(q.from) + '……' : '像平时打字一样回答'}">${esc(prev?.answer || '')}</textarea>
      <div class="qhint">别修饰：口头禅、语气词、表情、错别字、敷衍的“嗯嗯”都原样保留。不想答就跳过。</div>
      <div class="qactions">
        <button class="btn ghost small" id="qPrev" type="button" ${editing || lastQA() ? '' : 'disabled'}>${editing ? '取消修改' : '改上一题'}</button>
        ${editing ? '' : '<button class="btn ghost small" id="qSkip" type="button">跳过</button>'}
        <span class="spacer"></span><span class="kbd">Ctrl / ⌘ + Enter</span>
        <button class="btn" id="qSubmit" type="button">${editing ? '保存修改' : '下一题'}</button>
      </div></div>`;
    const ta = $('#ans');
    autosize(ta);
    ta.focus({ preventScroll: true });
    ta.setSelectionRange(ta.value.length, ta.value.length);
    ta.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); submitAnswer(); }
    });
    $('#qSubmit').onclick = submitAnswer;
    $('#qPrev').onclick = () => {
      if (cur.editing) { cur = null; return renderCollect(); }
      const a = lastQA();
      if (!a) return;
      cur = { q: { id: a.qid, cat: a.cat, type: a.type, from: a.from, text: a.text, gen: a.gen }, editing: a.id, shownAt: Date.now() };
      drawQ();
    };
    if ($('#qSkip')) $('#qSkip').onclick = () => { S.skipped.push(cur.q.id); cur = null; save(); renderCollect(); };
  }

  function submitAnswer() {
    const val = $('#ans').value.replace(/^\s*\n/, '').replace(/\s+$/, '');
    if (!val.trim()) { toast('写点什么吧，哪怕一个字也行～'); return; }
    if (cur.editing) {
      const a = S.answers.find((x) => x.id === cur.editing);
      if (a) { a.answer = val; a.edited = Date.now(); }
      toast('已修改');
    } else {
      const q = cur.q;
      S.answers.push({ id: uid(), qid: q.id, cat: q.cat, type: q.type, from: q.from, text: q.text, answer: val, ts: Date.now(), dur: Date.now() - cur.shownAt, gen: q.gen || undefined });
      const n = qaCount();
      if (S.tier === 1 && !nextQ()) toast('一档完成！可以去蒸馏了');
      else if (n % 50 === 0) toast(`已经答了 ${n} 题！随时可以去「蒸馏」看看效果`);
    }
    cur = null;
    save();
    renderCollect();
  }

  function drawDone() {
    const p = progress();
    const tierDone = S.tier !== 1 ? '<p>已经达到这一档的目标。可以先去蒸馏，也可以继续加量。</p>'
      : p.n >= p.t ? `<p>一档的 ${p.t} 条攒够了，现在就能蒸馏出一个粗略的你；想更像，就升到二档。</p>`
      : `<p>一档的题都过了一遍（跳过 ${QBANK.T1.filter((q) => S.skipped.includes(q.id)).length} 道），还差 ${p.t - p.n} 条。去「聊天」再聊几句，或者直接升到二档。</p>`;
    $('#qCard').innerHTML = `<div class="card done">
      <div class="big">${p.n}</div><p class="muted">条回答</p>${tierDone}
      <div class="row wrap center">
        <a class="btn" href="#distill">去蒸馏</a>
        ${S.tier === 1 ? '<button class="btn ghost" data-act="up2" type="button">升到二档</button>' : '<button class="btn ghost" data-act="more" type="button">目标再加 100 条</button>'}
        ${S.tier === 2 ? '<button class="btn ghost" data-act="up3" type="button">升到三档</button>' : ''}
        ${S.skipped.length ? '<button class="btn ghost" data-act="unskip" type="button">把跳过的题找回来</button>' : ''}
      </div></div>`;
  }

  function drawNeedGen() {
    if (genBusy) {
      $('#qCard').innerHTML = '<div class="card done"><p class="typing">模型正在读你的回答，准备追问新问题</p></div>';
      return;
    }
    if (!apiReady() || genErr) {
      $('#qCard').innerHTML = `<div class="card done">
        <div class="big">${qaCount()}</div><p class="muted">条回答</p>
        <p>${genErr ? '出题失败：' + esc(genErr) : '内置题库都答完（或跳过）了。配置好 API 后，模型会读你的回答，然后接着追问新问题。'}</p>
        <div class="row wrap center">
          ${genErr ? '<button class="btn" data-act="gen" type="button">重试</button>' : '<a class="btn" href="#setup">去配置 API</a>'}
          <button class="btn ghost" data-act="free" type="button">去自由书写</button>
          ${S.skipped.length ? '<button class="btn ghost" data-act="unskip" type="button">把跳过的题找回来</button>' : ''}
        </div></div>`;
      return;
    }
    genMore();
  }

  async function genMore() {
    if (genBusy) return;
    genBusy = true;
    genErr = '';
    drawNeedGen();
    try {
      const asked = S.answers.filter((a) => isQA(a) && a.type !== 'talk').map((a) => a.text);
      const qs = await Distill.generateQuestions(S.answers.filter((a) => a.answer), asked, cfg(), 10);
      if (!qs.length) throw new Error('模型没有出题，再试一次');
      S.gen.push(...qs);
      save();
    } catch (e) {
      genErr = e.message || String(e);
    }
    genBusy = false;
    if (location.hash === '#collect' && pane === 'qa') renderCollect();
  }

  function bindCollect() {
    $('#v-collect .tabs').addEventListener('click', (e) => {
      const t = e.target.closest('.tab');
      if (!t) return;
      pane = t.dataset.pane;
      renderCollect();
    });
    $('#qCard').addEventListener('click', (e) => {
      const b = e.target.closest('[data-act]');
      if (!b) return;
      const act = b.dataset.act;
      if (act === 'up2') { S.tier = 2; toast('已升到二档'); }
      else if (act === 'up3') { S.tier = 3; toast('已升到三档'); }
      else if (act === 'more') { if (S.tier === 2) S.target2 = Math.min(1000, S.target2 + 100); else S.target3 = (S.target3 || qaCount()) + 100; if (S.tier === 2 && qaCount() >= 1000) { S.tier = 3; toast('二档最多 1000 条，已升到三档'); } }
      else if (act === 'unskip') { S.skipped = []; toast('跳过的题回来了'); }
      else if (act === 'gen') { genErr = ''; }
      else if (act === 'free') { pane = 'free'; }
      save();
      renderCollect();
    });

    // 自由书写
    $('#freeShuffle').onclick = () => { freeSug = QBANK.FREE_PROMPTS[Math.floor(Math.random() * QBANK.FREE_PROMPTS.length)]; renderFree(); };
    $('#freeSave').onclick = () => {
      const text = $('#freeText').value.trim();
      if (!text) return toast('正文还是空的');
      S.answers.push({ id: uid(), qid: 'free-' + uid(), cat: 'free', type: 'free', text: $('#freeTitle').value.trim() || freeSug, answer: text, ts: Date.now() });
      $('#freeText').value = '';
      $('#freeTitle').value = '';
      save();
      toast('保存好了');
      renderFree();
    };
    autosize($('#freeText'), 700);

    // 导入
    $$('input[name=impMode]').forEach((r) => r.addEventListener('change', () => {
      $('#impNameRow').classList.toggle('hidden', impMode() !== 'chat');
      $('#impPreview').innerHTML = '';
    }));
    $('#impFile').addEventListener('change', async (e) => {
      const f = e.target.files[0];
      if (!f) return;
      $('#impText').value = await f.text();
      e.target.value = '';
      toast(`已读取 ${f.name}`);
    });
    $('#impParse').onclick = parseImport;
    $('#impPreview').addEventListener('click', (e) => {
      const sp = e.target.closest('[data-speaker]');
      if (sp) { $('#impName').value = sp.dataset.speaker; return parseImport(); }
      if (e.target.closest('#impConfirm')) confirmImport();
    });
  }

  let freeSug = '';
  function renderFree() {
    if (!freeSug) freeSug = QBANK.FREE_PROMPTS[Math.floor(Math.random() * QBANK.FREE_PROMPTS.length)];
    $('#freeSug').textContent = '灵感：' + freeSug;
    const frees = S.answers.filter((a) => a.type === 'free' && a.cat === 'free');
    $('#freeCount').textContent = frees.length ? `已写 ${frees.length} 篇，共 ${frees.reduce((s, a) => s + len(a.answer), 0)} 字` : '';
  }

  const impMode = () => ($('input[name=impMode]:checked') || {}).value || 'chat';
  let impResult = null;

  function parseImport() {
    const raw = $('#impText').value;
    if (!raw.trim()) return toast('先粘贴内容');
    const out = $('#impPreview');
    if (impMode() === 'mine') {
      const paras = raw.split(/\n\s*\n/).map((s) => s.trim()).filter(Boolean);
      impResult = { mode: 'mine', paras };
      out.innerHTML = `<div class="info">识别为 ${paras.length} 段文字，共 ${paras.reduce((s, p) => s + len(p), 0)} 字。</div>
        <button class="btn accent" id="impConfirm" type="button">确认导入</button>`;
      return;
    }
    const name = $('#impName').value.trim();
    const r = Distill.parseChat(raw, name);
    impResult = { mode: 'chat', ...r };
    const spk = r.speakers.slice(0, 30).map((s) => `<button class="btn small ${s === name ? '' : 'ghost'}" data-speaker="${esc(s)}" type="button">${esc(s)}</button>`).join(' ');
    if (!r.messages) {
      out.innerHTML = '<div class="info">没认出聊天格式。请确认每条消息是“名字: 内容”，或“名字 + 时间”独占一行、下面跟内容。也可以改用“整段都是我写的”。</div>';
      return;
    }
    if (!name || (!r.pairs.length && !r.solo.length)) {
      out.innerHTML = `<div class="info">识别到 ${r.messages} 条消息、${r.speakers.length} 位发言人。${name ? `没找到叫“${esc(name)}”的人，` : ''}哪个是你？点一下：</div><div class="row wrap">${spk}</div>`;
      return;
    }
    const sample = r.pairs.slice(0, 3).map((p) => `<div class="item"><div class="item-q">【${esc(p.from)}】${esc(p.text)}</div><div class="item-a">【你】${esc(p.answer)}</div></div>`).join('');
    out.innerHTML = `<div class="info">共 ${r.messages} 条消息。你的回复里有 <b>${r.pairs.length}</b> 组能和对方的上一句配对，另有 ${r.solo.length} 条单独的消息。下面是前几组：</div>
      <div class="list">${sample}</div>
      <div class="row wrap" style="margin-top:12px"><button class="btn accent" id="impConfirm" type="button">确认导入</button><span class="muted small">发言人：${r.speakers.slice(0, 8).map(esc).join('、')}</span></div>`;
  }

  function confirmImport() {
    if (!impResult) return;
    const ts = Date.now();
    let n = 0;
    if (impResult.mode === 'mine') {
      for (const p of impResult.paras) { S.answers.push({ id: uid(), qid: 'imp-' + uid(), cat: 'import', type: 'free', text: '我写的文字', answer: p, ts }); n++; }
    } else {
      for (const p of impResult.pairs) { S.answers.push({ id: uid(), qid: 'imp-' + uid(), cat: 'import', type: 'reply', from: p.from, text: p.text, answer: p.answer, ts }); n++; }
      for (const t of impResult.solo) { S.answers.push({ id: uid(), qid: 'imp-' + uid(), cat: 'import', type: 'free', text: '聊天中主动发的消息', answer: t, ts }); n++; }
    }
    impResult = null;
    $('#impText').value = '';
    $('#impPreview').innerHTML = '';
    save();
    toast(`导入了 ${n} 条`);
  }

  /* ---------- 聊天采集 ---------- */
  let talkBusy = null; // 'open' 正在开场 | 'reply' 对方正在回
  let talkCtl = null;
  let talkTimer = null;
  let revealTimer = null;
  let talkShown = Infinity; // 已经显示出来的消息条数，其余的还在“正在输入”
  let talkErr = '';
  const talkOn = () => location.hash === '#collect' && pane === 'talk';
  const lastIsMe = (t) => !!(t && t.msgs.length && t.msgs[t.msgs.length - 1].me);

  /* 上次提交之后：对方说的几条 + 我回的几条 */
  function talkPending(t) {
    const seg = t.msgs.slice(t.cut || 0);
    const i = seg.findIndex((m) => m.me);
    if (i < 0) return null;
    return { theirs: seg.slice(0, i).map((m) => m.text), mine: seg.slice(i).filter((m) => m.me).map((m) => m.text) };
  }

  /* 把我这一轮的回复存成一条语料 */
  function talkCommit() {
    const t = S.talk;
    const p = t && talkPending(t);
    if (!p || !p.mine.length) return;
    const ans = p.mine.join('\n');
    t.cut = t.msgs.length;
    if (!p.theirs.length) {
      // 对方没回（比如出错了）我又补了几句：并进上一轮
      const prev = [...S.answers].reverse().find((a) => a.scene === t.id);
      if (prev) { prev.answer += '\n' + ans; save(); return; }
    }
    S.answers.push({ id: uid(), qid: `talk-${t.id}-${t.turns}`, cat: 'talk', type: 'talk', kind: t.kind, rel: t.rel, from: t.name, scene: t.id, k: t.turns, text: p.theirs.join('\n'), answer: ans, ts: Date.now() });
    t.turns++;
    const n = qaCount();
    const pr = progress();
    if (Number.isFinite(pr.t) && n === pr.t) toast('这一档的目标达成啦！可以去「蒸馏」了，也可以接着聊');
    else if (n % 50 === 0) toast(`已经攒了 ${n} 条回复！`);
    save();
    renderProgress();
  }

  function talkStop() {
    clearTimeout(talkTimer);
    clearTimeout(revealTimer);
    talkCtl?.abort();
    talkCtl = null;
    talkBusy = null;
    if (S.talk) talkShown = S.talk.msgs.length;
  }

  /* 换一个人：先把没存的回复存好，再开新场景 */
  async function talkStart() {
    talkCommit();
    talkStop();
    talkErr = '';
    if (!apiReady()) return renderTalkBox();
    S.talk = null;
    talkBusy = 'open';
    renderTalkBox();
    const ctl = (talkCtl = new AbortController());
    try {
      const sc = await Talk.open(cfg(), { who: S.talkWho, myName: S.name, profile: S.talkProfile, recent: S.talkTopics.slice(-12), signal: ctl.signal });
      if (talkCtl !== ctl) return;
      S.talk = sc;
      S.talkTopics = [...S.talkTopics, sc.topic].slice(-30);
      talkShown = 0;
      save();
    } catch (e) {
      if (talkCtl !== ctl) return;
      if (e.name !== 'AbortError') talkErr = e.message || String(e);
    }
    talkCtl = null;
    talkBusy = null;
    revealTalk();
  }

  /* 我停下来之后，让对方回 */
  async function talkReply() {
    clearTimeout(talkTimer);
    const t = S.talk;
    if (!t || t.ended || talkBusy) return;
    const inp = $('#tkIn');
    if (inp.value.trim()) { talkTimer = setTimeout(talkReply, 4000); return; } // 我还在打字，等一等
    talkCommit();
    if (!lastIsMe(t)) return;
    talkBusy = 'reply';
    talkErr = '';
    renderTalkBox();
    const ctl = (talkCtl = new AbortController());
    try {
      const r = await Talk.reply(cfg(), t, { myName: S.name, profile: S.talkProfile, signal: ctl.signal });
      if (talkCtl !== ctl || S.talk !== t) return;
      const ts = Date.now();
      talkShown = t.msgs.length;
      t.msgs.push(...r.lines.map((text) => ({ me: false, text, ts })));
      if (r.ended) t.ended = true;
      save();
    } catch (e) {
      if (talkCtl !== ctl) return;
      if (e.name !== 'AbortError') talkErr = e.message || String(e);
    }
    talkCtl = null;
    talkBusy = null;
    revealTalk();
  }

  /* 对方的消息一条一条冒出来，中间显示“正在输入” */
  function revealTalk() {
    clearTimeout(revealTimer);
    const t = S.talk;
    if (!t || talkShown >= t.msgs.length) {
      if (t) talkShown = t.msgs.length;
      return renderTalkBox();
    }
    renderTalkBox();
    const next = t.msgs[talkShown];
    const ms = next.me ? 0 : Math.min(1800, 400 + [...next.text].length * 45);
    revealTimer = setTimeout(() => { if (S.talk === t) { talkShown++; revealTalk(); } }, ms);
  }

  function talkSend() {
    const inp = $('#tkIn');
    const v = inp.value.replace(/^\s*\n/, '').replace(/\s+$/, '');
    if (!v.trim()) return;
    const t = S.talk;
    if (!t || t.ended) return;
    if (talkBusy || talkShown < t.msgs.length) return toast('等 TA 说完～');
    t.msgs.push({ me: true, text: v, ts: Date.now() });
    talkShown = t.msgs.length;
    talkErr = '';
    save();
    inp.value = '';
    inp.dispatchEvent(new Event('input'));
    clearTimeout(talkTimer);
    talkTimer = setTimeout(talkReply, 1600);
    renderTalkBox();
  }

  function renderTalk() {
    const sel = $('#tkWho');
    if (!sel.options.length) sel.innerHTML = Talk.WHO.map((w) => `<option>${esc(w)}</option>`).join('');
    sel.value = Talk.WHO.includes(S.talkWho) ? S.talkWho : '随机';
    if (document.activeElement !== $('#tkProfile')) $('#tkProfile').value = S.talkProfile || '';
    if (apiReady() && !S.talk && !talkBusy && !talkErr) return talkStart();
    renderTalkBox();
    // 刷新页面前我发了消息但对方还没回：接着让对方回
    if (S.talk && !S.talk.ended && !talkBusy && !talkErr && lastIsMe(S.talk)) {
      clearTimeout(talkTimer);
      talkTimer = setTimeout(talkReply, 800);
    }
  }

  function renderTalkBox() {
    const box = $('#tkBox');
    const t = S.talk;
    const composer = (on) => $('#tkComposer').classList.toggle('hidden', !on);
    $('#tkAv').textContent = t ? firstChar(t.name) : '…';
    $('#tkName').textContent = t ? t.name : talkBusy === 'open' ? '正在找人…' : '聊天';
    $('#tkSub').textContent = !t ? '' : t.kind === 'post' ? '网友 · 帖子' : `${t.rel} · ${Talk.KIND_NAME[t.kind]}`;
    if (!apiReady()) {
      box.innerHTML = `<div class="empty">聊天模式要先接入一个模型：AI 会扮演你的朋友、家人、同事来找你聊天，你只管回。<br>DeepSeek、Kimi、通义这些都行，聊一轮花不了几分钱。
        <div class="row wrap center" style="margin-top:14px"><a class="btn" href="#setup">去接入模型</a><button class="btn ghost" data-tk="qa" type="button">先答题（不用模型）</button></div></div>`;
      return composer(false);
    }
    if (!t) {
      box.innerHTML = talkBusy === 'open' ? '<div class="empty"><span class="dots"><i></i><i></i><i></i></span><br>正在找人陪你聊…</div>'
        : talkErr ? `<div class="empty">没连上：${esc(talkErr)}<div class="row center" style="margin-top:14px"><button class="btn" data-tk="next" type="button">再试一次</button></div></div>` : '';
      return composer(false);
    }
    const av = esc(firstChar(t.name));
    const lead = t.kind === 'dm' ? `${esc(t.name)}给你发来消息` : t.kind === 'moment' ? `${esc(t.name)}发了条朋友圈，在下面评论吧` : '刷到一个帖子，在下面评论吧';
    let h = `<div class="talk-sys">${lead} · 你停下来 TA 才会回</div>`;
    t.msgs.slice(0, Math.min(talkShown, t.msgs.length)).forEach((m, i) => {
      if (i === 0 && !m.me && t.kind !== 'dm') h += `<div class="post"><div class="post-head"><span class="avatar">${av}</span><b>${esc(t.name)}</b><span class="muted small">${t.kind === 'post' ? '发帖' : '朋友圈'}</span></div><div class="post-body">${esc(m.text)}</div></div>`;
      else if (m.me) h += `<div class="msg me"><span class="avatar">我</span><div class="bubble">${esc(m.text)}</div></div>`;
      else h += `<div class="msg"><span class="avatar">${av}</span><div class="bubble">${esc(m.text)}</div></div>`;
    });
    const typing = talkBusy === 'reply' || talkShown < t.msgs.length;
    if (typing) h += `<div class="msg"><span class="avatar">${av}</span><div class="bubble dots" aria-label="对方正在输入"><i></i><i></i><i></i></div></div>`;
    if (talkErr && !typing) h += `<div class="talk-sys err">没收到 TA 的回复：${esc(talkErr)} <button class="btn small ghost" data-tk="retry" type="button">重试</button></div>`;
    if (t.ended && !typing) h += `<div class="talk-end"><div class="talk-sys">${esc(t.name)} 下线了 · 这段聊了 ${t.turns} 轮，都存进语料了</div><button class="btn" data-tk="next" type="button">下一位</button></div>`;
    box.innerHTML = h;
    composer(!t.ended);
    $('#tkIn').placeholder = t.kind !== 'dm' && !t.turns ? '写评论…' : `回复${t.name}…`;
    if (talkOn()) window.scrollTo(0, document.body.scrollHeight);
  }

  function bindTalk() {
    const inp = $('#tkIn');
    autosize(inp, 200);
    $('#tkSend').addEventListener('mousedown', (e) => e.preventDefault()); // 手机上点发送不收起键盘
    $('#tkSend').onclick = talkSend;
    inp.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && e.keyCode !== 229) { e.preventDefault(); talkSend(); }
    });
    inp.addEventListener('input', () => {
      // 打了字又删掉：重新开始等对方回
      if (!inp.value.trim() && !talkBusy && lastIsMe(S.talk) && !S.talk.ended) { clearTimeout(talkTimer); talkTimer = setTimeout(talkReply, 1600); }
    });
    $('#tkWho').addEventListener('change', (e) => { S.talkWho = e.target.value; save(); talkStart(); });
    $('#tkNext').onclick = () => talkStart();
    $('#tkProfile').addEventListener('change', (e) => { S.talkProfile = e.target.value.trim(); save(); toast('记住了，之后来找你的人会参考这个'); });
    $('#tkBox').addEventListener('click', (e) => {
      const b = e.target.closest('[data-tk]');
      if (!b) return;
      const act = b.dataset.tk;
      if (act === 'next') talkStart();
      else if (act === 'retry') { talkErr = ''; talkReply(); }
      else if (act === 'qa') { pane = 'qa'; renderCollect(); }
    });
  }

  /* ---------- 语料 ---------- */
  let dataPage = 1;
  function renderData() {
    renderFinger();
    const cats = [...new Set(S.answers.map((a) => a.cat))];
    const sel = $('#dataCat');
    const keep = sel.value;
    sel.innerHTML = '<option value="">全部类别</option>' + cats.map((c) => `<option value="${esc(c)}">${esc(QBANK.CATS[c]?.name || c)}</option>`).join('');
    sel.value = cats.includes(keep) ? keep : '';
    renderList();
  }

  function renderFinger() {
    const st = Distill.stats(S.answers);
    if (!st) { $('#finger').innerHTML = '<div class="empty">还没有语料。先去答几道题吧。</div>'; return; }
    const tiles = [
      [st.n, '条语料'], [st.chars.toLocaleString(), '总字数'], [st.avg, '平均每条字数'], [st.short + '%', '十字以内的短回复'],
      [st.endPeriod + '%', '用句号结尾'], [st.noEndPunct + '%', '结尾不带标点'], [st.emojiPer100, '每百字表情数'], [st.latinRatio + '%', '英文字母占比'],
    ];
    const bars = (title, rows, empty) => {
      const max = Math.max(1, ...rows.map((r) => r[1]));
      return `<div><h4>${title}</h4>${rows.length ? rows.map(([k, v]) => `<div class="bar"><span class="lab" title="${esc(k)}">${esc(k)}</span><span class="track"><span class="fill" style="width:${((v / max) * 100).toFixed(0)}%;display:block"></span></span><span class="val">${v}</span></div>`).join('') : `<p class="muted small">${empty}</p>`}</div>`;
    };
    $('#finger').innerHTML = `<div class="tiles">${tiles.map(([b, s]) => `<div class="tile"><b>${esc(b)}</b><span>${esc(s)}</span></div>`).join('')}</div>
      <div class="bars">
        ${bars('语气词', st.partTop, '几乎不用语气词')}
        ${bars('常用表情', st.emoTop, '几乎不用表情')}
        ${bars('反复出现的说法', st.phrases.slice(0, 8), '语料再多一些才看得出来')}
      </div>
      <p class="muted small" style="margin-top:12px">笑声“哈哈”出现 ${st.haha} 次，平均 ${st.hahaLen} 个哈；感叹号 ${st.exclaim} 个，问号 ${st.question} 个，省略号 ${st.ellipsis} 处，波浪号 ${st.tilde} 个；${st.multiline}% 的回复会分成多行发。</p>`;
  }

  function filtered() {
    const q = $('#dataSearch').value.trim().toLowerCase();
    const c = $('#dataCat').value;
    return [...S.answers].reverse().filter((a) => (!c || a.cat === c) && (!q || (a.text + '\n' + a.answer + '\n' + (a.from || '')).toLowerCase().includes(q)));
  }

  function itemQ(a) {
    if (a.type === 'talk') return `【${a.from}·${a.kind === 'dm' ? a.rel : Talk.KIND_NAME[a.kind] || '聊天'}】${a.text}`;
    if (a.type === 'reply') return `【${a.from || '对方'}】${a.text}`;
    if (a.type === 'rewrite') return `【改写】${a.text}`;
    return a.text;
  }

  function renderList() {
    const list = filtered();
    $('#dataCount').textContent = `${S.answers.length} 条`;
    const shown = list.slice(0, dataPage * 50);
    $('#dataList').innerHTML = shown.length ? shown.map((a) => `
      <div class="item" data-id="${esc(a.id)}">
        <div class="item-meta"><span class="chip">${esc(QBANK.CATS[a.cat]?.name || a.cat)}</span>${a.gen ? '<span class="chip hot">AI 追问</span>' : ''}<span>${esc(fmtTime(a.ts))}</span><span class="sp"></span><button data-op="edit" type="button">修改</button><button data-op="del" type="button">删除</button></div>
        <div class="item-q">${esc(itemQ(a))}</div>
        <div class="item-a">${esc(a.answer)}</div>
      </div>`).join('') : `<div class="empty">${S.answers.length ? '没有符合条件的' : '还没有语料'}</div>`;
    $('#dataMore').classList.toggle('hidden', list.length <= shown.length);
  }

  function bindData() {
    $('#dataSearch').addEventListener('input', () => { dataPage = 1; renderList(); });
    $('#dataCat').addEventListener('change', () => { dataPage = 1; renderList(); });
    $('#dataMore').onclick = () => { dataPage++; renderList(); };
    $('#dataList').addEventListener('click', async (e) => {
      const b = e.target.closest('[data-op]');
      if (!b) return;
      const el = b.closest('.item');
      const a = S.answers.find((x) => x.id === el.dataset.id);
      if (!a) return;
      const op = b.dataset.op;
      if (op === 'del') {
        if (!(await ask('删除这条语料？', '删除'))) return;
        S.answers = S.answers.filter((x) => x !== a);
        save(); renderData();
      } else if (op === 'edit') {
        const box = el.querySelector('.item-a');
        box.innerHTML = `<textarea class="inp" rows="3">${esc(a.answer)}</textarea><div class="row end" style="margin-top:8px"><button class="btn small ghost" data-op="cancel" type="button">取消</button><button class="btn small" data-op="save" type="button">保存</button></div>`;
        const ta = box.querySelector('textarea');
        autosize(ta);
        ta.focus();
      } else if (op === 'save') {
        const v = el.querySelector('textarea').value.trim();
        if (!v) return toast('不能为空，不想要可以删除');
        a.answer = v; a.edited = Date.now();
        save(); renderFinger(); renderList();
      } else if (op === 'cancel') {
        renderList();
      }
    });
    $('#exportJson').onclick = () => {
      const data = { app: 'self-distill', v: 1, exportedAt: new Date().toISOString(), name: S.name, tier: S.tier, target2: S.target2, target3: S.target3, answers: S.answers, skipped: S.skipped, gen: S.gen, persona: S.persona, personaAt: S.personaAt, personaModel: S.personaModel };
      download(`自我蒸馏备份-${today()}.json`, JSON.stringify(data, null, 1), 'application/json');
    };
    $('#importJson').addEventListener('change', async (e) => {
      const f = e.target.files[0];
      e.target.value = '';
      if (!f) return;
      try {
        const d = JSON.parse(await f.text());
        if (!Array.isArray(d.answers)) throw new Error('不是本工具导出的备份文件');
        const have = new Set(S.answers.map((a) => a.id));
        const add = d.answers.filter((a) => a && a.id && typeof a.answer === 'string' && !have.has(a.id));
        S.answers.push(...add);
        S.answers.sort((x, y) => (x.ts || 0) - (y.ts || 0));
        const genIds = new Set(S.gen.map((g) => g.id));
        S.gen.push(...(d.gen || []).filter((g) => g && g.id && !genIds.has(g.id)));
        S.skipped = [...new Set([...S.skipped, ...(d.skipped || [])])];
        if (!S.persona && d.persona) { S.persona = d.persona; S.personaAt = d.personaAt || 0; S.personaModel = d.personaModel || ''; }
        if (!S.name && d.name) S.name = d.name;
        save(); renderData();
        toast(`合并导入了 ${add.length} 条（已有的自动跳过）`);
      } catch (err) {
        toast('导入失败：' + err.message);
      }
    });
    $('#restoreSkipped').onclick = () => { const n = S.skipped.length; S.skipped = []; save(); toast(n ? `恢复了 ${n} 道跳过的题` : '没有跳过的题'); };
    $('#clearAll').onclick = async () => {
      if (!(await ask('清空全部回答、说明书、对话和盲测记录？此操作不可撤销，建议先导出备份。', '全部清空'))) return;
      const keepSettings = S.settings;
      talkStop();
      talkErr = '';
      talkShown = Infinity;
      S = fresh();
      S.settings = keepSettings;
      ensureOrder2();
      cur = null;
      save(); renderData();
      toast('已清空');
    };
  }

  /* ---------- 蒸馏 ---------- */
  let distillCtl = null;

  function renderDistill() {
    $('#myName').value = S.name;
    const qa = qaCount();
    const free = S.answers.filter((a) => a.cat === 'free').length;
    const imp = S.answers.filter((a) => a.cat === 'import').length;
    const c = cfg();
    const corpus = Distill.corpusText(S.answers, S.name || '我').length;
    const chunkChars = effChunk();
    const parts = Math.max(1, Math.ceil(corpus / chunkChars));
    const talk = talkCount();
    const warn = !S.answers.length ? '<br><b>还没有语料。</b>先去聊几句吧。'
      : S.answers.length < 30 ? '<br>语料还很少，说明书会比较粗略。建议至少攒够一档（50 条）。' : '';
    $('#distillInfo').innerHTML = `共 <b>${S.answers.length}</b> 条语料（聊天 ${talk}，答题 ${qa - talk}，自由书写 ${free}，导入 ${imp}），整理后约 <b>${corpus.toLocaleString()}</b> 字，
      ${parts > 1 ? `将分 <b>${parts}</b> 段分析再汇总（共调用 ${parts + 1} 次）` : '一次调用完成'}。<br>
      模型：${apiReady() ? esc(PROVIDERS[c.provider].name + ' · ' + c.model) : '<a href="#setup">还没配置</a>'}${warn}`;
    $('#persona').value = S.persona;
    renderPersonaMeta();
  }

  function effChunk() {
    const n = Math.max(8000, Number(S.settings.chunkChars) || 60000);
    return cfg().provider === 'claudeai' ? Math.min(n, 50000) : n;
  }

  function renderPersonaMeta() {
    $('#personaMeta').textContent = S.persona ? `${fmtTime(S.personaAt)}${S.personaModel ? ' · ' + S.personaModel : ''}` : '';
  }

  async function runDistill() {
    if (!S.answers.length) return toast('还没有语料，先去聊几句吧');
    if (needApi()) return;
    S.name = $('#myName').value.trim() || S.name || '我';
    save();
    const logEl = $('#distillLog');
    logEl.classList.remove('hidden');
    logEl.textContent = '';
    const log = (m) => { logEl.textContent += `[${new Date().toLocaleTimeString('zh-CN', { hour12: false })}] ${m}\n`; logEl.scrollTop = logEl.scrollHeight; };
    const ta = $('#persona');
    const before = ta.value;
    ta.value = '';
    distillCtl = new AbortController();
    $('#distillGo').disabled = true;
    $('#distillStop').classList.remove('hidden');
    const c = cfg();
    log(`使用 ${PROVIDERS[c.provider].name} · ${c.model}`);
    try {
      const text = await Distill.buildPersona(S.answers, {
        name: S.name, settings: c, chunkChars: effChunk(), log, signal: distillCtl.signal,
        onDelta: (d, full) => { ta.value = full; ta.scrollTop = ta.scrollHeight; },
      });
      if (!text.trim()) throw new Error('模型返回了空内容');
      S.persona = text.trim();
      ta.value = S.persona;
      S.personaAt = Date.now();
      S.personaN = S.answers.length;
      S.personaModel = `${PROVIDERS[c.provider].name} · ${c.model}`;
      save();
      log('完成！');
      toast('蒸馏完成，去「分身」页和 TA 聊聊吧');
    } catch (e) {
      log(e.name === 'AbortError' ? '已停止。已经生成的部分留在下面，可以手动保存。' : '出错：' + e.message);
      if (!ta.value.trim()) ta.value = before;
    } finally {
      distillCtl = null;
      $('#distillGo').disabled = false;
      $('#distillStop').classList.add('hidden');
      renderPersonaMeta();
    }
  }

  function bindDistill() {
    $('#myName').addEventListener('change', (e) => { S.name = e.target.value.trim(); save(); });
    $('#distillGo').onclick = runDistill;
    $('#distillStop').onclick = () => distillCtl?.abort();
    $('#personaSave').onclick = () => {
      S.persona = $('#persona').value.trim();
      if (!S.personaAt) S.personaAt = Date.now();
      if (!S.personaModel) S.personaModel = '手动编辑';
      save(); renderPersonaMeta(); toast('已保存');
    };
    $('#personaCopy').onclick = () => copy($('#persona').value);
    const nm = () => S.name || '我';
    $('#dlPersona').onclick = () => {
      if (!$('#persona').value.trim()) return toast('还没有说明书');
      download(`${nm()}-人格说明书.md`, $('#persona').value, 'text/markdown');
    };
    $('#dlPrompt').onclick = () => {
      if (!S.answers.length) return toast('还没有语料');
      download(`${nm()}-分身提示词.md`, Distill.exportPrompt(nm(), $('#persona').value.trim(), S.answers), 'text/markdown');
    };
    $('#dlJsonl').onclick = () => {
      if (!S.answers.length) return toast('还没有语料');
      download(IN_CLAUDE ? `${nm()}-微调数据-jsonl.txt` : `${nm()}-微调数据.jsonl`, Distill.exportJSONL(nm(), S.answers), 'application/jsonl');
    };
  }

  /* ---------- 对话 ---------- */
  let chatCtl = null;
  const REL_OPTS = [...Object.keys(QBANK.RELATIONS), '自定义'];

  function twinBubbles(content, typing = false) {
    const parts = String(content || '').split(/\n\s*\n/).map((s) => s.trim()).filter(Boolean);
    if (!parts.length) parts.push('');
    const av = esc(firstChar(S.name || '我'));
    return parts.map((p, i) => `<div class="msg"><span class="avatar">${av}</span><div class="bubble ${typing && i === parts.length - 1 ? 'typing' : ''}">${esc(p)}</div></div>`).join('');
  }
  const userBubble = (t) => `<div class="msg me"><span class="avatar">你</span><div class="bubble">${esc(t)}</div></div>`;

  function renderChat() {
    const name = S.name || '我的分身';
    $('#twinName').textContent = name;
    $('#twinAvatar').textContent = firstChar(S.name || '我');
    $('#twinSub').textContent = !S.answers.length ? '还没有语料' : S.persona ? `说明书 + ${S.answers.length} 条原话` : `还没蒸馏，只靠 ${S.answers.length} 条原话模仿`;
    const realN = S.answers.filter((a) => a.type === 'talk' || a.cat === 'import').length;
    const tip = !S.answers.length ? ''
      : realN < 30 ? `分身现在只见过你 ${realN} 条真实聊天，其余 ${S.answers.length - realN} 条是答题和书写。答题时人会比平时拘谨、敷衍，分身容易学成“人机”。去<a href="#collect">「聊天」</a>多聊几轮（50 轮以上更好），再回<a href="#distill">「蒸馏」</a>重新生成说明书，会像很多。`
      : S.persona && S.personaN && S.answers.length >= S.personaN + 30 ? `上次蒸馏之后你又攒了 ${S.answers.length - S.personaN} 条语料，去<a href="#distill">「蒸馏」</a>重新生成一次说明书会更像。` : '';
    $('#twinTip').innerHTML = tip;
    $('#twinTip').classList.toggle('hidden', !tip);
    const sel = $('#relSel');
    if (!sel.options.length) sel.innerHTML = REL_OPTS.map((r) => `<option>${esc(r)}</option>`).join('');
    sel.value = REL_OPTS.includes(S.relation) ? S.relation : '好朋友';
    $('#relCustom').classList.toggle('hidden', sel.value !== '自定义');
    $('#relCustom').value = S.customRelation;
    renderMessages();
  }

  function renderMessages() {
    const box = $('#chatBox');
    if (!S.answers.length) {
      box.innerHTML = '<div class="empty">分身还没有任何语料。<br><a href="#collect">先去攒点语料</a>，至少攒够一档效果才像样。</div>';
    } else if (!S.chat.length) {
      box.innerHTML = `<div class="empty">跟${esc(S.name || '你的分身')}打个招呼吧。${S.persona ? '' : '<br>提示：先去<a href="#distill">蒸馏</a>生成说明书，会像得多。'}</div>`;
    } else {
      box.innerHTML = S.chat.map((m) => `<div class="group">${m.role === 'user' ? userBubble(m.content) : twinBubbles(m.content)}</div>`).join('');
    }
    box.scrollTop = box.scrollHeight;
    window.scrollTo(0, document.body.scrollHeight);
  }

  function relArgs() {
    const custom = S.relation === '自定义';
    return { relation: custom ? '' : S.relation, customRelation: custom ? S.customRelation.trim() : '' };
  }

  async function sendChat() {
    if (chatCtl) return;
    const inp = $('#chatIn');
    const t = inp.value.trim();
    if (!t) return;
    if (!S.answers.length) return toast('分身还没有语料，先去聊几句吧');
    if (needApi()) return;
    inp.value = '';
    if (!S.chat.length) $('#chatBox').innerHTML = '';
    S.chat.push({ role: 'user', content: t });
    const box = $('#chatBox');
    const ug = document.createElement('div');
    ug.className = 'group';
    ug.innerHTML = userBubble(t);
    box.appendChild(ug);
    const holder = document.createElement('div');
    holder.className = 'group';
    holder.innerHTML = twinBubbles('', true);
    box.appendChild(holder);
    window.scrollTo(0, document.body.scrollHeight);

    const recent = S.chat.filter((m) => m.role === 'user').slice(-3).map((m) => m.content).join(' ');
    const ra = relArgs();
    const examples = Distill.pickExamples(S.answers, { query: recent, relation: ra.relation, k: Number(S.settings.exampleK) || 40, maxChars: 9000 });
    const system = Distill.twinSystem({ name: S.name || '我', persona: S.persona, examples, ...ra, think: true });

    chatCtl = new AbortController();
    $('#chatSend').classList.add('hidden');
    $('#chatStop').classList.remove('hidden');
    let full = '';
    try {
      full = await LLM.chat(cfg(), {
        system, messages: S.chat.slice(-30), size: 'short', temperature: Number(S.settings.temperature), effort: 'low', signal: chatCtl.signal,
        onDelta: (d, f) => { full = f; holder.innerHTML = twinBubbles(Distill.stripThink(f), true); window.scrollTo(0, document.body.scrollHeight); },
      });
    } catch (e) {
      if (e.name !== 'AbortError') {
        S.chat.pop();
        holder.remove();
        ug.remove();
        inp.value = t;
        toast('出错了：' + e.message, 6000);
      }
    }
    const said = Distill.stripThink(full).trim();
    if (said) {
      S.chat.push({ role: 'assistant', content: said });
      holder.innerHTML = twinBubbles(said);
    } else if (S.chat[S.chat.length - 1]?.role === 'user' && holder.isConnected) {
      holder.remove();
    }
    chatCtl = null;
    $('#chatSend').classList.remove('hidden');
    $('#chatStop').classList.add('hidden');
    save();
    inp.focus();
  }

  function bindChat() {
    $('#chatSend').onclick = sendChat;
    $('#chatStop').onclick = () => chatCtl?.abort();
    $('#chatIn').addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && e.keyCode !== 229) { e.preventDefault(); sendChat(); }
    });
    $('#relSel').addEventListener('change', (e) => { S.relation = e.target.value; $('#relCustom').classList.toggle('hidden', S.relation !== '自定义'); save(); });
    $('#relCustom').addEventListener('input', (e) => { S.customRelation = e.target.value; save(); });
    $('#chatClear').onclick = async () => { if (!S.chat.length || (await ask('清空聊天记录？', '清空'))) { S.chat = []; save(); renderMessages(); } };
  }

  /* ---------- 盲测 ---------- */
  let testCur = null;
  let testBusy = false;

  function renderTest() {
    const { rounds, fooled } = S.test;
    $('#testScore').innerHTML = [
      [rounds, '轮'], [rounds - fooled, '次认出了自己'], [fooled, '次被分身骗到'], [rounds ? Math.round((fooled / rounds) * 100) + '%' : '—', '伪装成功率'],
    ].map(([b, s]) => `<div class="tile"><b>${esc(b)}</b><span>${esc(s)}</span></div>`).join('');
    drawTest();
  }

  function testContext(item) {
    if (item.type === 'talk') {
      const prev = S.answers.filter((a) => a.scene === item.scene && (a.k || 0) < (item.k || 0)).sort((x, y) => (x.k || 0) - (y.k || 0)).slice(-2);
      const them = (t) => String(t || '').split('\n').filter(Boolean).map((l) => `<div class="msg"><span class="avatar">${esc(firstChar(item.from))}</span><div class="bubble">${esc(l)}</div></div>`).join('');
      const me = (t) => String(t || '').split('\n').filter(Boolean).map((l) => `<div class="msg me"><span class="avatar">我</span><div class="bubble">${esc(l)}</div></div>`).join('');
      return `<div class="sim"><div class="from">${esc(item.from)} · ${esc(item.kind === 'dm' ? item.rel : Talk.KIND_NAME[item.kind] || '聊天')}</div>${prev.map((a) => them(a.text) + me(a.answer)).join('')}${them(item.text)}</div>`;
    }
    if (item.type === 'reply') return `<div class="sim"><div class="from">${esc(item.from)}</div><div class="msg"><span class="avatar">${esc(firstChar(item.from))}</span><div class="bubble">${esc(item.text)}</div></div></div>`;
    if (item.type === 'rewrite') return `<div class="qtext">这句话换成你会怎么说？</div><div class="quote">${esc(item.text)}</div>`;
    return `<div class="qtext">${esc(item.text)}</div>`;
  }

  function drawTest() {
    const box = $('#testCard');
    if (testBusy) { box.innerHTML = `<div class="card">${testCur ? testContext(testCur.item) : ''}<p class="typing muted">分身正在作答</p></div>`; return; }
    if (!testCur) { box.innerHTML = ''; return; }
    const { item, opts, chosen } = testCur;
    const reveal = chosen != null;
    const right = reveal && opts[chosen].real;
    box.innerHTML = `<div class="card">${testContext(item)}
      <p class="muted">${reveal ? '' : '哪一个是你自己写的？'}</p>
      <div class="vs">${opts.map((o, i) => `<button class="opt ${reveal ? (o.real ? 'real' : 'fake') : ''}" data-i="${i}" type="button" ${reveal ? 'disabled' : ''}><span class="tag">${'AB'[i]}${reveal ? (o.real ? ' · 真的你' : ' · 分身') : ''}</span>${esc(o.text)}</button>`).join('')}</div>
      ${reveal ? `<div class="verdict" style="color:${right ? 'var(--ok)' : 'var(--accent)'}">${right ? '认出来了，那句才是你。' : '被骗了！分身已经以假乱真。'}</div>` : ''}
    </div>`;
  }

  async function testRound() {
    if (testBusy) return;
    const cands = S.answers.filter((a) => ['q', 'reply', 'rewrite', 'talk'].includes(a.type) && a.cat !== 'import' && len(a.answer.trim()) >= 2);
    if (cands.length < 10) return toast('至少要有 10 条回答才能盲测');
    if (needApi()) return;
    const item = cands[Math.floor(Math.random() * cands.length)];
    testCur = { item, opts: [], chosen: null };
    testBusy = true;
    drawTest();
    try {
      const { relation, msg } = Distill.asPrompt(item);
      const isTalk = item.type === 'talk' && item.scene;
      const pool = isTalk ? S.answers.filter((a) => a.scene !== item.scene) : S.answers; // 同一段聊天的其他回复不给分身看
      const examples = Distill.pickExamples(pool, { query: msg, relation, k: Number(S.settings.exampleK) || 40, maxChars: 9000, exclude: item.id });
      const system = Distill.twinSystem({ name: S.name || '我', persona: S.persona, examples, relation, think: true });
      const messages = isTalk ? Distill.talkHistory(S.answers, item) : [{ role: 'user', content: msg }];
      let fake = await LLM.chat(cfg(), { system, messages, size: 'short', temperature: Number(S.settings.temperature), effort: 'low' });
      fake = Distill.stripThink(fake).trim().replace(/\n\s*\n/g, '\n');
      if (!fake) throw new Error('分身没有作答');
      testCur.opts = shuffle([{ real: true, text: item.answer }, { real: false, text: fake }]);
    } catch (e) {
      testCur = null;
      toast('出错了：' + e.message, 6000);
    }
    testBusy = false;
    drawTest();
  }

  function bindTest() {
    $('#testGo').onclick = testRound;
    $('#testReset').onclick = () => { S.test = { rounds: 0, fooled: 0 }; save(); renderTest(); };
    $('#testCard').addEventListener('click', (e) => {
      const b = e.target.closest('.opt');
      if (!b || !testCur || testCur.chosen != null) return;
      testCur.chosen = Number(b.dataset.i);
      S.test.rounds++;
      if (!testCur.opts[testCur.chosen].real) S.test.fooled++;
      save();
      renderTest();
    });
  }

  /* ---------- 设置 ---------- */
  function renderSettings() {
    const sel = $('#sProv');
    if (!sel.options.length) {
      sel.innerHTML = Object.entries(PROVIDERS)
        .filter(([id]) => (IN_CLAUDE ? id === 'claudeai' : id !== 'claudeai'))
        .map(([id, p]) => `<option value="${id}">${esc(p.name)}</option>`).join('');
    }
    const c = cfg();
    const p = PROVIDERS[c.provider];
    const builtin = c.provider === 'claudeai';
    sel.value = c.provider;
    for (const id of ['#rowBase', '#rowKey', '#rowProxy', '#sFetch']) $(id).classList.toggle('hidden', builtin);
    $('#claudeNote').classList.toggle('hidden', !IN_CLAUDE);
    $('#sModelLbl').textContent = builtin ? '模型档位' : '模型';
    $('#sHint').textContent = p.hint || (p.kind === 'anthropic' ? 'Claude 原生接口。网页直连已开启浏览器访问头；新模型会自动设置思考力度（effort）。'
      : p.kind === 'gemini' ? 'Gemini 原生接口，Key 在 Google AI Studio 创建。' : 'OpenAI 兼容接口。');
    $('#sBase').value = c.base;
    $('#sKey').value = c.key;
    $('#sKey').placeholder = p.noKey ? '本地模型可以不填' : 'sk-...';
    $('#sModel').value = c.model;
    $('#modelList').innerHTML = (perOf(c.provider).fetched || p.models).map((m) => `<option value="${esc(m)}">`).join('');
    $('#sRemember').checked = !!S.settings.remember;
    $('#sProxy').checked = !!S.settings.useProxy;
    $('#proxyRow').classList.toggle('hidden', !S.settings.useProxy);
    $('#sProxyUrl').value = S.settings.proxyUrl;
    $('#sTemp').value = S.settings.temperature;
    $('#sTempV').textContent = Number(S.settings.temperature).toFixed(2);
    $('#sMaxOut').value = S.settings.maxOut;
    $('#sChunk').value = S.settings.chunkChars;
    $('#sK').value = S.settings.exampleK;
  }

  function bindSettings() {
    $('#sProv').addEventListener('change', (e) => { S.settings.provider = e.target.value; $('#sTestOut').textContent = ''; save(); renderSettings(); });
    $('#sBase').addEventListener('change', (e) => {
      const p = S.settings.provider;
      const v = e.target.value.trim().replace(/\/+$/, '');
      perOf(p).base = v === PROVIDERS[p].base ? '' : v;
      save();
    });
    $('#sKey').addEventListener('input', (e) => { perOf(S.settings.provider).key = e.target.value.trim(); save(); });
    $('#sKeyShow').onclick = () => {
      const k = $('#sKey');
      k.type = k.type === 'password' ? 'text' : 'password';
      $('#sKeyShow').textContent = k.type === 'password' ? '显示' : '隐藏';
    };
    $('#sModel').addEventListener('input', (e) => { perOf(S.settings.provider).model = e.target.value.trim(); save(); });
    $('#sRemember').addEventListener('change', (e) => { S.settings.remember = e.target.checked; save(); toast(e.target.checked ? 'Key 会保存在本机浏览器' : 'Key 只在这个标签页里有效'); });
    $('#sProxy').addEventListener('change', (e) => {
      S.settings.useProxy = e.target.checked;
      $('#proxyRow').classList.toggle('hidden', !e.target.checked);
      if (e.target.checked && location.protocol === 'file:') toast('代理需要用 node server.js 启动后，通过 http://localhost:8787 打开本页', 6000);
      save();
    });
    $('#sProxyUrl').addEventListener('change', (e) => { S.settings.proxyUrl = e.target.value.trim(); save(); });
    $('#sTemp').addEventListener('input', (e) => { S.settings.temperature = Number(e.target.value); $('#sTempV').textContent = S.settings.temperature.toFixed(2); save(); });
    $('#sMaxOut').addEventListener('change', (e) => { S.settings.maxOut = Math.max(512, Number(e.target.value) || 8192); save(); });
    $('#sChunk').addEventListener('change', (e) => { S.settings.chunkChars = Math.max(8000, Number(e.target.value) || 60000); save(); });
    $('#sK').addEventListener('change', (e) => { S.settings.exampleK = Math.min(200, Math.max(5, Number(e.target.value) || 40)); save(); });

    $('#sFetch').onclick = async () => {
      const b = $('#sFetch');
      b.disabled = true;
      try {
        const list = await LLM.listModels(cfg());
        if (!list.length) throw new Error('服务商没有返回模型');
        perOf(S.settings.provider).fetched = list;
        save();
        $('#modelList').innerHTML = list.map((m) => `<option value="${esc(m)}">`).join('');
        toast(`拉取到 ${list.length} 个模型，点模型输入框选择`);
        $('#sModel').focus();
      } catch (e) {
        toast('拉取失败：' + e.message, 6000);
      }
      b.disabled = false;
    };

    $('#sTest').onclick = async () => {
      const out = $('#sTestOut');
      if (!apiReady()) { out.textContent = '先把 Key 和模型填完整'; return; }
      out.textContent = '连接中…';
      const t0 = performance.now();
      try {
        const r = await LLM.chat(cfg(), { messages: [{ role: 'user', content: '这是一次连接测试，请只回复“收到”两个字。' }], size: 'short', temperature: 0.2, effort: 'low' });
        out.style.color = 'var(--ok)';
        out.textContent = `连接成功，${Math.round(performance.now() - t0)}ms，模型回复：${r.trim().slice(0, 30)}`;
      } catch (e) {
        out.style.color = 'var(--bad)';
        out.textContent = e.message;
      }
    };
  }

  /* ---------- 路由 ---------- */
  const RENDER = { home: renderHome, collect: renderCollect, data: renderData, distill: renderDistill, chat: renderChat, test: renderTest, setup: renderSettings };

  function route() {
    const v = (location.hash || '#home').slice(1);
    const view = RENDER[v] ? v : 'home';
    $$('.view').forEach((el) => el.classList.toggle('on', el.id === 'v-' + view));
    $$('#nav a').forEach((a) => a.classList.toggle('active', a.getAttribute('href') === '#' + view));
    RENDER[view]();
    if (view !== 'chat') window.scrollTo(0, 0);
  }

  load().catch((e) => toast('读取本地数据失败：' + e.message)).finally(() => {
    bindHome();
    bindCollect();
    bindTalk();
    bindData();
    bindDistill();
    bindChat();
    bindTest();
    bindSettings();
    window.addEventListener('hashchange', route);
    window.addEventListener('beforeunload', () => { if (saveTimer) persist(); });
    document.addEventListener('visibilitychange', () => { if (document.hidden) { clearTimeout(saveTimer); persist(); } });
    route();
  });
})();
