/* Sai Agent – vanilla JS PWA. No libraries, no build step.
   Data stays in this phone's localStorage. Keys go only to the AI provider you pick. */
(function () {
'use strict';

const APP_NAME = 'Sai Agent';
const PREVIEW = !!window.__SAI_PREVIEW;
const LKG_MODE = !!window.__SAI_LKG;
const $ = (s, r) => (r || document).querySelector(s);
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const now = () => Date.now();
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

/* ================= Safe storage (self-heal for corrupt keys) ================= */
const K = {
  settings: 'sai_settings', chat: 'sai_chat', mem: 'sai_memory', todos: 'sai_todos',
  health: 'sai_health_log', prov: 'sai_provider_stats', upg: 'sai_upgrades', ver: 'sai_ver'
};
const DEFAULT_SETTINGS = {
  groqKey: '', geminiKey: '', orKey: '',
  groqModels: 'openai/gpt-oss-120b, qwen/qwen3.8-27b, openai/gpt-oss-20b',
  geminiModel: 'gemini-4-hydrogen, gemini-3.8-flash, gemini-3.5-flash-lite',
  orModel: 'openrouter/free',
  usePollinations: true, autoWeb: true, autoUpgrade: true, autoFix: true, usePuter: true, puterUser: '', cloudSync: true, cloudAsked: false, lang: 'auto', deepResearch: true, useHF: true, hfToken: '', hfSpace: '', gClientId: '113138402554-jils5euk4mqhl39bq9gauq9nu4624v9r.apps.googleusercontent.com', xUrl: '', xKey: '', xModel: '',
  theme: 'dark', voiceLang: 'te-IN', tts: false,
  ghToken: '', ghOwner: 'Saibabu-Dev-Test', ghRepo: 'Sai-agent', ghBranch: 'main',
  setupDone: false
};
const store = {
  get(key, def) {
    let raw = null;
    try { raw = localStorage.getItem(key); } catch (e) { return def; }
    if (raw == null) return def;
    try { return JSON.parse(raw); } catch (e) {
      // corrupt -> back it up, reset, log
      try { localStorage.setItem('sai_bak_' + key + '_' + now(), raw.slice(0, 200000)); } catch (_) {}
      try { localStorage.removeItem(key); } catch (_) {}
      logHealth('error', 'Corrupt data "' + key + '" reset chesam (backup undi)');
      return def;
    }
  },
  set(key, val) {
    if (PREVIEW) return true;
    try { localStorage.setItem(key, JSON.stringify(val)); return true; } catch (e) {
      // quota full -> trim chat and retry once
      if (key !== K.chat) {
        try { const c = store.get(K.chat, []); localStorage.setItem(K.chat, JSON.stringify(c.slice(-80))); localStorage.setItem(key, JSON.stringify(val)); return true; } catch (_) {}
      }
      logHealth('error', 'Storage save fail: ' + key + ' – ' + e.message);
      return false;
    }
  }
};

/* ================= Health log ================= */
let healthLog = [];
function logHealth(level, msg) {
  try {
    healthLog.push({ t: now(), level, msg: String(msg).slice(0, 500) });
    if (healthLog.length > 80) healthLog = healthLog.slice(-80);
    if (!PREVIEW) localStorage.setItem(K.health, JSON.stringify(healthLog));
  } catch (_) {}
}
try { healthLog = JSON.parse(localStorage.getItem(K.health) || '[]'); if (!Array.isArray(healthLog)) healthLog = []; } catch (_) { healthLog = []; }

/* ================= State ================= */
let S = Object.assign({}, DEFAULT_SETTINGS, store.get(K.settings, {}));
if (!S.gClientId) S.gClientId = DEFAULT_SETTINGS.gClientId;
// migrate: gemini-2.5-* retired on 2026-12-01
if (!S.geminiModel || /gemini-2\.5/.test(S.geminiModel)) S.geminiModel = DEFAULT_SETTINGS.geminiModel;
if (!S.ghOwner) S.ghOwner = DEFAULT_SETTINGS.ghOwner;
if (!S.ghRepo || S.ghRepo === 'sai-agent') S.ghRepo = DEFAULT_SETTINGS.ghRepo;
let chat = store.get(K.chat, []);
let convs = store.get('sai_convs', null);
let deletedConvs = store.get('sai_conv_del', []);
if (!Array.isArray(deletedConvs)) deletedConvs = [];
function convTitle(msgs) { const u = (msgs || []).find((m) => m && m.role === 'user' && m.content); return u ? String(u.content).replace(/^\/\w+\s*/, '').replace(/\s+/g, ' ').trim().slice(0, 40) || 'Kotha chat' : 'Kotha chat'; }
if (!Array.isArray(convs) || !convs.length) { convs = [{ id: 'c' + now(), title: convTitle(chat), t: now(), pin: false, msgs: Array.isArray(chat) ? chat : [] }]; }
convs = convs.filter((c) => c && c.id && Array.isArray(c.msgs));
if (!convs.length) convs = [{ id: 'c' + now(), title: 'Kotha chat', t: now(), pin: false, msgs: [] }];
let curConv = store.get('sai_cur', '') ;
if (!convs.some((c) => c.id === curConv)) curConv = convs.slice().sort((a, b) => b.t - a.t)[0].id;
chat = convs.find((c) => c.id === curConv).msgs;
let memory = store.get(K.mem, []);
let todos = store.get(K.todos, []);
let provStats = store.get(K.prov, {});
let upgrades = store.get(K.upg, []);
function validateState() {
  if (!Array.isArray(chat)) { chat = []; logHealth('warn', 'chat reset'); }
  chat = chat.filter((m) => m && typeof m.content === 'string' && (m.role === 'user' || m.role === 'assistant' || m.role === 'sys'));
  if (!Array.isArray(memory)) memory = [];
  memory = memory.filter((m) => m && typeof m.text === 'string');
  if (!Array.isArray(todos)) todos = [];
  todos = todos.filter((t) => t && typeof t.text === 'string');
  if (!provStats || typeof provStats !== 'object' || Array.isArray(provStats)) provStats = {};
  if (!Array.isArray(upgrades)) upgrades = [];
}
validateState();
{ const c = convs.find((x) => x.id === curConv); if (c) c.msgs = chat; }
const saveSettings = () => store.set(K.settings, S);
const cleanChat = () => chat.map((m) => { if (!m._full) return m; const c = Object.assign({}, m); delete c._full; return c; });
function touchLocal() { try { localStorage.setItem('sai_local_t', String(now())); } catch (_) {} try { cloudSaveSoon(); } catch (_) {} }
function saveConvs() {
  const ok = store.set('sai_convs', convs);
  if (!ok) { const old = convs.filter((c) => !c.pin && c.id !== curConv).sort((a, b) => a.t - b.t); for (const c of old.slice(0, 5)) c.msgs = c.msgs.slice(-20); store.set('sai_convs', convs); }
  store.set('sai_cur', curConv);
}
const saveChat = () => {
  if (chat.length > 200) chat = chat.slice(-200);
  let c = convs.find((x) => x.id === curConv);
  if (!c) { c = { id: curConv || 'c' + now(), title: 'Kotha chat', t: now(), pin: false, msgs: [] }; curConv = c.id; convs.push(c); }
  c.msgs = cleanChat(); c.t = now(); if (!c.title || c.title === 'Kotha chat') c.title = convTitle(c.msgs);
  saveConvs(); try { localStorage.removeItem(K.chat); } catch (_) {}
  touchLocal(); try { if (document.getElementById('drawer') && document.getElementById('drawer').classList.contains('show')) renderDrawer(); } catch (_) {}
};
const saveMem = () => { store.set(K.mem, memory); touchLocal(); };
const saveTodos = () => { store.set(K.todos, todos); touchLocal(); };
const saveProv = () => store.set(K.prov, provStats);

/* ================= Global error catcher + UI auto-recover ================= */
let recovering = false;
function onGlobalError(msg) {
  logHealth('error', msg);
  try { autoFixError(msg); } catch (_) {}
  if (recovering) return;
  recovering = true;
  setTimeout(() => {
    try {
      validateState();
      if (!$('#msgs') || !$('#inp')) { location.reload(); return; }
      renderAll();
    } catch (e) {
      logHealth('error', 'Recover fail: ' + e.message);
    }
    recovering = false;
  }, 300);
}
window.onerror = function (message, source, line, col, err) {
  onGlobalError('JS error: ' + message + (line ? ' (line ' + line + ')' : ''));
  return false;
};
window.addEventListener('unhandledrejection', (e) => {
  const r = e.reason;
  if (r && r.name === 'AbortError') return;
  onGlobalError('Promise error: ' + (r && r.message ? r.message : String(r)));
});
(window.__SAI_EARLY_ERRORS || []).forEach((m) => logHealth('error', 'Boot: ' + m));

/* ================= Small UI helpers ================= */
let toastT;
function toast(t, ms) {
  const el = $('#toast'); if (!el) return;
  el.textContent = t; el.classList.add('show');
  clearTimeout(toastT); toastT = setTimeout(() => el.classList.remove('show'), ms || 2600);
}
function applyTheme() { document.body.classList.toggle('light', S.theme === 'light'); const m = document.querySelector('meta[name=theme-color]'); if (m) m.content = S.theme === 'light' ? '#f6f4ef' : '#0f1720'; }
function fmtTime(t) { try { return new Date(t).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }); } catch (_) { return ''; } }

/* ================= Light markdown ================= */
function inlineMd(s) {
  s = esc(s);
  s = s.replace(/`([^`\n]+)`/g, '<code>$1</code>');
  s = s.replace(/\*\*([^*\n]+)\*\*/g, '<b>$1</b>');
  s = s.replace(/(^|[^*\w])\*([^*\n]+)\*(?!\w)/g, '$1<i>$2</i>');
  s = s.replace(/\[([^\]\n]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
  s = s.replace(/(^|[\s(])(https?:\/\/[^\s<)]+)/g, '$1<a href="$2" target="_blank" rel="noopener">$2</a>');
  return s;
}
function md(text) {
  const out = [];
  const parts = String(text).split(/```/);
  parts.forEach((part, i) => {
    if (i % 2 === 1) {
      const nl = part.indexOf('\n');
      const lang = nl > -1 ? part.slice(0, nl).trim() : '';
      const code = nl > -1 ? part.slice(nl + 1) : part;
      out.push('<div class="cb"><button class="cp">Copy</button>' + (/^html?$/i.test(lang) ? '<button class="cp run" style="right:62px">▶ Run</button>' : '') + '<pre><code data-lang="' + esc(lang) + '">' + esc(code.replace(/\n$/, '')) + '</code></pre></div>');
      return;
    }
    const lines = part.split('\n');
    let list = null, para = [];
    const flushP = () => { if (para.length) { out.push('<p>' + para.map(inlineMd).join('<br>') + '</p>'); para = []; } };
    const flushL = () => { if (list) { out.push('<' + list.t + '>' + list.items.map((x) => '<li>' + inlineMd(x) + '</li>').join('') + '</' + list.t + '>'); list = null; } };
    lines.forEach((ln) => {
      let m;
      if ((m = ln.match(/^\s*[-*•]\s+(.*)/))) { flushP(); if (!list || list.t !== 'ul') { flushL(); list = { t: 'ul', items: [] }; } list.items.push(m[1]); }
      else if ((m = ln.match(/^\s*\d+[.)]\s+(.*)/))) { flushP(); if (!list || list.t !== 'ol') { flushL(); list = { t: 'ol', items: [] }; } list.items.push(m[1]); }
      else if ((m = ln.match(/^#{1,6}\s+(.*)/))) { flushP(); flushL(); out.push('<h4>' + inlineMd(m[1]) + '</h4>'); }
      else if (!ln.trim()) { flushP(); flushL(); }
      else { flushL(); para.push(ln); }
    });
    flushP(); flushL();
  });
  return out.join('');
}

/* ================= Tags: [REMEMBER: ] [TODO: | ] [IMAGE: ] ================= */
const TAG_RE = /\[(REMEMBER|TODO|CALENDAR|EMAIL|GOOGLE|ROBOT|FREECHECK|IMAGE|PHOTO|VIDEO|APP|UPGRADE)\s*:\s*([^\]]*)\]/gi;
function stripThink(t) { return t.replace(/<think>[\s\S]*?(<\/think>|$)/g, ''); }
function visibleText(t) {
  // hide complete tags and a half-written tag at the end while streaming
  return stripThink(t).replace(TAG_RE, '').replace(/\[(R|RE|REM|REME|REMEM|REMEMB|REMEMBE|REMEMBER|T|TO|TOD|TODO|C|CA|CAL|CALE|CALEN|CALEND|CALENDA|CALENDAR|E|EM|EMA|EMAI|EMAIL|G|GO|GOO|GOOG|GOOGL|GOOGLE|RO|ROB|ROBO|ROBOT|F|FR|FRE|FREE|FREEC|FREECH|FREECHE|FREECHEC|FREECHECK|I|IM|IMA|IMAG|IMAGE|P|PH|PHO|PHOT|PHOTO|V|VI|VID|VIDE|VIDEO|A|AP|APP|U|UP|UPG|UPGR|UPGRA|UPGRAD|UPGRADE)(\s*:[^\]]*)?$/i, '').replace(/\n{3,}/g, '\n\n').trim();
}
function imgSize(prompt) {
  const t = String(prompt).toLowerCase();
  if (/portrait|vertical|reel|story|9:16|phone wallpaper|status/.test(t)) return [768, 1344];
  if (/landscape|wide|16:9|youtube|thumbnail|banner|cover/.test(t)) return [1344, 768];
  return [1024, 1024];
}
function imgUrl(prompt, seed) {
  seed = seed == null ? Math.floor(Math.random() * 1e9) : seed;
  const [w, h] = imgSize(prompt);
  return 'https://image.pollinations.ai/prompt/' + encodeURIComponent(prompt.trim().slice(0, 600)) + '?width=' + w + '&height=' + Math.round(h / WM_KEEP) + '&model=flux&nologo=true&seed=' + seed;
}
/* free Pollinations puts its logo in the bottom strip -> ask a bit taller, then cut that strip off (no watermark) */
const WM_KEEP = 0.92;
async function cropWatermark(blob) {
  const bm = await createImageBitmap(blob); const h = Math.round(bm.height * WM_KEEP);
  const c = document.createElement('canvas'); c.width = bm.width; c.height = h; c.getContext('2d').drawImage(bm, 0, 0, bm.width, h, 0, 0, bm.width, h);
  return await new Promise((ok) => c.toBlob((b) => ok(b || blob), 'image/jpeg', 0.93));
}
/* exact-prompt helper: Telugu / mixed text -> faithful English (no additions) */
async function exactPrompt(p) {
  const nonLatin = (p.match(/[^\x00-\x7F]/g) || []).length;
  if (nonLatin < 3 || !providers().length) return p;
  try {
    let out = '';
    await callLLM([{ role: 'system', content: 'Translate this image request into one English image prompt. Keep EVERY detail exactly (people, colours, count, text, place, style). Add nothing, remove nothing. Reply with the prompt only.' }, { role: 'user', content: p }], (t) => { out += t; }, null, {});
    out = stripThink(out).trim().replace(/^"|"$/g, '');
    return out && out.length < 900 ? out : p;
  } catch (e) { return p; }
}
const HF_IMG_SPACE = 'black-forest-labs/FLUX.1-schnell';
async function hfImage(prompt) {
  const base = 'https://' + HF_IMG_SPACE.toLowerCase().replace(/[\/._]/g, '-') + '.hf.space/gradio_api';
  const [w, h] = imgSize(prompt);
  const hd = { 'Content-Type': 'application/json' }; if (S.hfToken) hd.Authorization = 'Bearer ' + hfTok();
  const r = await fetch(base + '/call/infer', { method: 'POST', headers: hd, body: JSON.stringify({ data: [prompt, 0, true, w, h, 4] }) });
  if (!r.ok) throw new Error('HF img ' + r.status);
  const { event_id } = await r.json();
  const txt = await (await fetch(base + '/call/infer/' + event_id, { headers: S.hfToken ? { Authorization: 'Bearer ' + hfTok() } : {} })).text();
  const ev = [...txt.matchAll(/event: (\w+)\ndata: (.*)/g)]; const last = ev[ev.length - 1];
  if (!last || last[1] !== 'complete') throw new Error('HF img ' + ((last && last[2]) || '').slice(0, 80));
  const d = JSON.parse(last[2])[0];
  return d.url || (base + '/file=' + d.path);
}
/* Puter = free monthly credits, NOT unlimited. When they run out it pops a "Low Balance / Upgrade" box,
   so after the first "insufficient" we stop calling Puter until next month and use the other free options. */
function puterOk() { return !!(S.usePuter && S.puterUser && !(S.puterLowUntil && Date.now() < S.puterLowUntil)); }
function hidePuterPopup() {
  const bad = /Low Balance|enough funding|Upgrade Now/i;
  Array.from(document.body.children).forEach((el) => { if (el.id === 'app' || el.id === 'toast' || el.id === 'sheet') return; const txt = (el.innerText || '') + ' ' + ((el.shadowRoot && el.shadowRoot.textContent) || ''); if (bad.test(txt)) el.remove(); });
  document.querySelectorAll('dialog[open]').forEach((d) => { const txt = (d.innerText || '') + ((d.shadowRoot && d.shadowRoot.textContent) || ''); if (bad.test(txt)) { try { d.close(); } catch (_) {} d.remove(); } });
}
function puterFail(e) {
  const t = String((e && (e.code || '')) + ' ' + ((e && (e.message || e.error)) || '') + ' ' + (e && e.status || ''));
  if (/insufficient|funding|balance|402/i.test(t)) { const d = new Date(); S.puterLowUntil = new Date(d.getFullYear(), d.getMonth() + 1, 1).getTime(); saveSettings(); try { logHealth('warn', 'Puter free credits aipoyayi – next month varaku off'); } catch (_) {}  [0, 300, 900, 2000].forEach((ms) => setTimeout(hidePuterPopup, ms)); }
  throw e;
}
async function puterImage(prompt) {
  const p = await puterReady(); if (!p) return null;
  const el = await p.ai.txt2img(prompt);
  return el && (el.src || String(el));
}
/* when the free image fails: retry -> HF FLUX (daily) -> Puter (monthly) */
async function imgFallback(im, prompt, wrap) {
  const tries = [
    async () => (S.useHF !== false ? hfImage(prompt) : null),
    async () => (puterOk() ? puterImage(prompt).catch(puterFail) : null),
    async () => {                                   // other free model on Pollinations (separate queue)
      const r = await fetch(imgUrl(prompt).replace('model=flux', 'model=turbo'), { mode: 'cors', credentials: 'omit' });
      if (!r.ok || !(r.headers.get('content-type') || '').startsWith('image/')) throw new Error('Pollinations turbo ' + r.status);
      let b = await r.blob(); try { b = await cropWatermark(b); } catch (_) {} return URL.createObjectURL(b);
    },
    async () => {                                   // last: wait for the next free Pollinations slot
      const wait = Math.max(0, polNext - Date.now());
      if (wait > 0) { const n = document.createElement('div'); n.className = 'meta'; n.textContent = '⏳ Free image slot kosam ' + Math.ceil(wait / 1000) + 's wait…'; im.parentNode && im.parentNode.after(n); await sleep(wait); n.remove(); }
      polNext = Date.now() + 46000;
      const r = await fetch(imgUrl(prompt), { mode: 'cors', credentials: 'omit' });
      if (!r.ok || !(r.headers.get('content-type') || '').startsWith('image/')) throw new Error('Pollinations ' + r.status);
      return URL.createObjectURL(await r.blob());
    }
  ];
  const step = (im.dataset.fb | 0);
  for (let i = step; i < tries.length; i++) {
    im.dataset.fb = i + 1;
    try { const u = await tries[i](); if (u) { im.src = u; if (wrap) wrap.href = u; return; } } catch (e) { logHealth('warn', 'image backup ' + (i + 1) + ': ' + ((e && e.message) || e)); }
  }
  im.replaceWith(Object.assign(document.createElement('div'), { className: 'meta', textContent: '🖼️ Ippudu anni free image options busy – 1 min taruvata malli /img try cheyyandi.' }));
}
function processTags(raw) {
  const images = [], notes = [], jobs = [];
  let m; TAG_RE.lastIndex = 0;
  const text = stripThink(raw);
  while ((m = TAG_RE.exec(text))) {
    const kind = m[1].toUpperCase(), body = m[2].trim();
    if (!body) continue;
    if (kind === 'REMEMBER') {
      if (!memory.some((x) => x.text.toLowerCase() === body.toLowerCase())) { memory.push({ id: now() + Math.random(), text: body, t: now() }); notes.push('🧠 Gurthu pettukunna: ' + body); }
    } else if (kind === 'TODO') {
      const [txt, when] = body.split('|').map((x) => (x || '').trim());
      let due = null;
      if (when) { const d = new Date(when); if (!isNaN(d)) due = d.getTime(); }
      const dup = todos.some((x) => !x.done && x.text.toLowerCase() === (txt || body).toLowerCase() && (x.due || 0) === (due || 0));
      if (dup) { notes.push('ℹ️ Ee to-do already undi: ' + (txt || body) + ' – malli add cheyyaledu.'); continue; }
      todos.push({ id: now() + Math.random(), text: txt || body, due, done: false, notified: false, t: now() });
      notes.push('✅ To-do add chesa: ' + (txt || body) + (due ? ' (⏰ ' + fmtTime(due) + ')' : ''));
    } else if (kind === 'CALENDAR' || kind === 'EMAIL' || kind === 'GOOGLE' || kind === 'ROBOT' || kind === 'FREECHECK') {
      jobs.push({ kind, body });
    } else if (kind === 'IMAGE') {
      images.push(imgUrl(body));
    } else if (kind === 'PHOTO') {
      images.push('wiki:' + body);
    } else if (kind === 'VIDEO' || kind === 'APP' || kind === 'UPGRADE') {
      jobs.push({ kind, body });
    }
  }
  if (notes.length) { saveMem(); saveTodos(); }
  return { text: visibleText(raw), images, notes, jobs };
}

/* ================= Real actions: Google Calendar + Gmail (free Google sign-in) =================
   Every action reports only what really happened (checked from Google's reply). */
const GSCOPE = ['calendar.events', 'gmail.send', 'gmail.readonly', 'drive.readonly', 'contacts.readonly', 'tasks', 'youtube.readonly'].map((x) => 'https://www.googleapis.com/auth/' + x).join(' ');
let gTok = store.get('sai_gtok', null), gClient = null;
function gOk() { return gTok && gTok.exp > now() + 60000 && gTok.sc === GSCOPE; }
function loadGis() { return window.google && google.accounts ? Promise.resolve() : new Promise((ok, no) => { const sc = document.createElement('script'); sc.src = 'https://accounts.google.com/gsi/client'; sc.onload = ok; sc.onerror = () => no(new Error('Google script load kaaledu')); document.head.appendChild(sc); }); }
async function gConnect() {   // must run from a tap
  if (!S.gClientId) throw new Error('Settings lo Google Client ID ledu');
  await loadGis();
  return new Promise((ok, no) => {
    gClient = google.accounts.oauth2.initTokenClient({ client_id: S.gClientId, scope: GSCOPE, callback: (r) => { if (r.error) return no(new Error('Google: ' + r.error)); gTok = { t: r.access_token, exp: now() + (r.expires_in || 3600) * 1000, sc: GSCOPE }; store.set('sai_gtok', gTok); ok(true); }, error_callback: (e) => no(new Error('Google login aagindi: ' + ((e && e.type) || ''))) });
    gClient.requestAccessToken({ prompt: gTok ? '' : 'consent' });
  });
}
async function gApi(url, body, method) {
  const r = await fetch(url, { method: method || (body ? 'POST' : 'GET'), headers: { Authorization: 'Bearer ' + gTok.t, 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined });
  const j = await r.json().catch(() => ({}));
  if (r.status === 401 || (r.status === 403 && /scope/i.test(JSON.stringify(j)))) { gTok = null; store.set('sai_gtok', null); }
  if (!r.ok) throw new Error('Google ' + r.status + ': ' + ((j.error && j.error.message) || r.statusText));
  return j;
}
function report(title, steps) { addSys('📋 **Task report: ' + title + '**\n' + steps.map((x) => (x[0] ? '✅ ' : '❌ ') + x[1]).join('\n')); }
function needGoogle(label, run) {   // show a tap button; popups need a tap
  const d = document.createElement('div'); d.className = 'msg sys';
  d.innerHTML = (S.gClientId ? '🔗 ' + esc(label) + ' kosam mee Google account connect cheyyali (okkasari, 1 hour valid).' : '🔗 Direct ga cheyyadaniki Google connect kavali. Owner (Sai) Settings ⚙️ lo free <b>Google Client ID</b> pettali.') + '<div class="chips">' + (S.gClientId ? '<button class="chip" data-a="g">🔗 Google connect & cheyyi</button>' : '') + '</div>';
  const b = d.querySelector('[data-a="g"]'); if (b) b.onclick = async () => { b.disabled = true; try { await gConnect(); d.remove(); await run(); } catch (e) { b.disabled = false; addSys('❌ ' + e.message); } };
  msgsEl().appendChild(d); scrollDown();
}
function calLink(title, d, e) { const z = (x) => x.toISOString().replace(/[-:]/g, '').replace(/\.\d{3}/, ''); return 'https://calendar.google.com/calendar/render?action=TEMPLATE&text=' + encodeURIComponent(title) + '&dates=' + z(d) + '/' + z(e) + '&details=' + encodeURIComponent('Sai Agent nunchi'); }
async function doCalendar(body) {
  const [title0, when, mins] = body.split('|').map((x) => (x || '').trim()); const title = title0 || 'Event';
  const d = new Date(when || ''); if (isNaN(d)) { report(title, [[false, 'Date/time ardham kaaledu – malli date & time tho cheppandi']]); return; }
  const e = new Date(d.getTime() + (parseInt(mins, 10) || 60) * 60000);
  const run = async () => {
    let tz = 'Asia/Kolkata'; try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone || tz; } catch (_) {}
    try {
      const j = await gApi('https://www.googleapis.com/calendar/v3/calendars/primary/events', { summary: title, description: 'Sai Agent add chesindi', start: { dateTime: d.toISOString(), timeZone: tz }, end: { dateTime: e.toISOString(), timeZone: tz }, reminders: { useDefault: true } });
      report(title, [[true, 'Google Calendar lo add chesa – ' + fmtTime(d.getTime())], [!!j.id, 'Google confirm chesindi (event id vachindi)'], [true, '[Calendar lo chudandi](' + j.htmlLink + ')']]);
    } catch (er) { report(title, [[false, 'Direct add fail: ' + er.message], [true, '[Button tho add cheyyandi](' + calLink(title, d, e) + ') → Save']]); }
  };
  if (gOk()) return run();
  addSys('📅 **' + esc(title) + '** – ' + fmtTime(d.getTime()) + '\n👉 [Google Calendar lo open chesi Save nokkandi](' + calLink(title, d, e) + ')');
  needGoogle('Calendar lo direct ga add', run);
}
const G = 'https://www.googleapis.com/';
const GACT = {
  async mail(q) {
    const l = await gApi('https://gmail.googleapis.com/gmail/v1/users/me/messages?maxResults=6&q=' + encodeURIComponent(q || 'in:inbox'));
    const out = [];
    for (const m of (l.messages || [])) { const d = await gApi('https://gmail.googleapis.com/gmail/v1/users/me/messages/' + m.id + '?format=metadata&metadataHeaders=From&metadataHeaders=Subject&metadataHeaders=Date'); const h = (n) => ((d.payload.headers || []).find((x) => x.name === n) || {}).value || ''; out.push('- From: ' + h('From') + ' | Subject: ' + h('Subject') + ' | Date: ' + h('Date') + ' | ' + (d.snippet || '').slice(0, 200)); }
    return out.length ? out.join('\n') : 'No emails found for: ' + (q || 'inbox');
  },
  async events(q) {
    const j = await gApi(G + 'calendar/v3/calendars/primary/events?singleEvents=true&orderBy=startTime&maxResults=10&timeMin=' + encodeURIComponent(new Date().toISOString()) + (q ? '&q=' + encodeURIComponent(q) : ''));
    return (j.items || []).map((e) => '- ' + (e.summary || '(no title)') + ' | ' + ((e.start && (e.start.dateTime || e.start.date)) || '')).join('\n') || 'No upcoming events.';
  },
  async drive(q) {
    const qq = q ? "fullText contains '" + q.replace(/'/g, "\\'") + "' and trashed=false" : 'trashed=false';
    const j = await gApi(G + 'drive/v3/files?pageSize=8&orderBy=modifiedTime desc&fields=files(name,webViewLink,modifiedTime)&q=' + encodeURIComponent(qq));
    return (j.files || []).map((f) => '- [' + f.name + '](' + f.webViewLink + ') | modified ' + f.modifiedTime.slice(0, 10)).join('\n') || 'No files found.';
  },
  async contacts(q) {
    await gApi('https://people.googleapis.com/v1/people:searchContacts?query=&readMask=names').catch(() => {});
    const j = await gApi('https://people.googleapis.com/v1/people:searchContacts?pageSize=8&readMask=names,phoneNumbers,emailAddresses&query=' + encodeURIComponent(q || ''));
    return (j.results || []).map((r) => { const p = r.person || {}; return '- ' + (((p.names || [])[0] || {}).displayName || '') + ' | ' + (p.phoneNumbers || []).map((x) => x.value).join(', ') + ' | ' + (p.emailAddresses || []).map((x) => x.value).join(', '); }).join('\n') || 'No contact found for: ' + q;
  },
  async tasks() {
    const j = await gApi('https://tasks.googleapis.com/tasks/v1/lists/@default/tasks?showCompleted=false&maxResults=20');
    return (j.items || []).map((t) => '- ' + t.title + (t.due ? ' (due ' + t.due.slice(0, 10) + ')' : '')).join('\n') || 'No open Google Tasks.';
  },
  async addtask(q) {
    const [title, due] = q.split(';').map((x) => (x || '').trim()); const b = { title }; if (due && !isNaN(new Date(due))) b.due = new Date(due).toISOString();
    const j = await gApi('https://tasks.googleapis.com/tasks/v1/lists/@default/tasks', b);
    return j.id ? 'DONE: Google Task added: ' + title : 'FAILED';
  },
  async youtube(q) {
    const j = await gApi(G + 'youtube/v3/search?part=snippet&type=video&maxResults=5&q=' + encodeURIComponent(q || ''));
    return (j.items || []).map((v) => '- [' + v.snippet.title + '](https://www.youtube.com/watch?v=' + v.id.videoId + ') | ' + v.snippet.channelTitle).join('\n') || 'No videos found.';
  }
};
async function doGoogle(body) {
  const [act0, ...rest] = body.split('|'); const act = act0.trim().toLowerCase().replace(/[^a-z]/g, ''); const q = rest.join('|').trim();
  const fn = GACT[act]; if (!fn) { report('Google ' + act, [[false, 'Ee pani naaku teliyadu: ' + act]]); return; }
  const run = async () => {
    setBusy(true);
    try {
      const data = await fn(q);
      let ans = data;
      try { const r = await callLLM([{ role: 'system', content: 'Answer the user\'s request ONLY from this real Google data. Reply in the user\'s style (Tenglish if unsure), short and clear, keep markdown links as they are. If the data does not answer it, say so. Never invent.' }, { role: 'user', content: 'REQUEST: ' + act + ' ' + q + '\n\nDATA:\n' + data }], null, null, { timeoutMs: 45000 }); ans = stripThink(r.text).trim() || data; } catch (_) {}
      addSys(ans);
      report('Google ' + act + (q ? ': ' + q : ''), [[!/^FAILED/.test(data), 'Mee Google account nunchi nijanga techa / chesa (' + act + ')']]);
    } catch (e) { report('Google ' + act, [[false, 'Fail: ' + e.message]]); }
    finally { setBusy(false); }
  };
  if (gOk()) return run();
  needGoogle(act + ' kosam', run);
}
/* ================= Browser robot (GitHub Actions, free) =================
   The phone writes a trigger, the robot answers with a one-time public key, the phone sends the task
   encrypted to it. Progress, questions and results come back AES-encrypted. Logins (cookies) stay
   saved encrypted with a vault key that only this phone has. */
const RB = 'robot';
const ab64 = (b) => btoa(String.fromCharCode(...new Uint8Array(b)));
const b64ab = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
async function rbGet(p) { try { const f = await ghGetFile(p, RB); return JSON.parse(f.text); } catch (e) { if (/404/.test(e.message)) return null; throw e; } }
async function rbPut(p, obj) { let sha; try { sha = (await ghGetFile(p, RB)).sha; } catch (_) {} return ghPutFile(p, JSON.stringify(obj), sha, 'robot', RB); }
function robotVault() { let v = store.get('sai_robot_vault', ''); if (!v) { v = ab64(crypto.getRandomValues(new Uint8Array(32))); store.set('sai_robot_vault', v); } return v; }
async function robotRun(task) {
  if (!ghReady()) { addSys('🔒 Browser robot owner (Sai) phone lo matrame pani chestundi (GitHub token kavali).'); return; }
  const id = 't' + now() + Math.floor(Math.random() * 1000);
  const card = document.createElement('div'); card.className = 'msg sys';
  const head = '🤖 <b>Browser robot</b>: ' + esc(task.slice(0, 160));
  const set = (html) => { card.innerHTML = head + '<div style="margin-top:6px">' + html + '</div>'; scrollDown(); };
  msgsEl().appendChild(card); set('⏳ Robot ni start chestunna (GitHub free computer, ~1 min)…');
  let key, lastN = 0, t0 = now();
  try {
    await rbPut('robot/out/' + id + '.json', { state: 'queued' });
    await rbPut('robot/in/' + id + '.json', { t: now() });
    while (now() - t0 < 50 * 60000) {
      await sleep(key ? 5000 : 6000);
      const o = await rbGet('robot/out/' + id + '.json').catch(() => null);
      if (!o) continue;
      if (o.state === 'expired') { set('❌ Robot task teesukoledu (time out). Malli cheppandi.'); report('Robot', [[false, 'Robot start ayyindi kani task andaledu']]); return; }
      if (o.state === 'ready' && !key) {
        const pub = await crypto.subtle.importKey('spki', b64ab(o.pub.replace(/-----[^-]+-----|\s/g, '')), { name: 'RSA-OAEP', hash: 'SHA-256' }, false, ['encrypt']);
        const raw = crypto.getRandomValues(new Uint8Array(32)); key = await crypto.subtle.importKey('raw', raw, 'AES-GCM', false, ['encrypt', 'decrypt']);
        const iv = crypto.getRandomValues(new Uint8Array(12));
        const body = { task, keys: { groq: S.groqKey || '', gemini: S.geminiKey || '', openrouter: S.orKey || '' }, vault: robotVault() };
        const c = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, new TextEncoder().encode(JSON.stringify(body)));
        const k = await crypto.subtle.encrypt({ name: 'RSA-OAEP' }, pub, raw);
        await rbPut('robot/msg/' + id + '.task.json', { k: ab64(k), iv: ab64(iv), c: ab64(c) });
        set('🔐 Task lock chesi pampa. Robot pani modalupettindi…'); continue;
      }
      if (!o.e || !key) continue;
      const d = JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: b64ab(o.e.iv) }, key, b64ab(o.e.c))));
      const logH = '<div class="meta" style="white-space:pre-wrap">' + esc((d.log || []).slice(-6).join('\n')) + '</div>';
      const shot = d.shot ? '<img src="data:image/jpeg;base64,' + d.shot + '" style="width:100%;border-radius:8px;margin-top:6px">' : '';
      if (d.state === 'running') set('⚙️ Pani chestunna…' + logH);
      else if (d.state === 'ask' && d.n > lastN) {
        set('❓ <b>' + esc(d.q) + '</b>' + shot + '<div style="display:flex;gap:6px;margin-top:6px"><input id="rbA' + id + '" type="' + (d.secret ? 'password' : 'text') + '" style="flex:1" autocomplete="off"><button class="chip" id="rbS' + id + '">Pampu</button></div>' + logH);
        const n = d.n;
        await new Promise((ok) => { card.querySelector('#rbS' + id).onclick = async () => { const v = card.querySelector('#rbA' + id).value; if (!v) return; const iv = crypto.getRandomValues(new Uint8Array(12)); const c = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, new TextEncoder().encode(JSON.stringify({ a: v }))); await rbPut('robot/msg/' + id + '.a' + n + '.json', { iv: ab64(iv), c: ab64(c) }); lastN = n; set('✅ Answer pampa (lock chesi). Robot continue chestundi…'); ok(); }; });
      } else if (d.state === 'done') {
        const r = d.result || {};
        set((r.ok ? '✅ ' : '❌ ') + md(r.text || '') + (r.url ? '<div class="meta">' + esc(r.url) + '</div>' : '') + shot + logH);
        report('Robot: ' + task.slice(0, 60), [[!!r.ok, r.ok ? 'Robot pani poorthi chesindi (screenshot lo chudandi)' : 'Robot poorthi cheyyaledu']]);
        chat.push({ role: 'sys', content: '🤖 Robot: ' + (r.ok ? '✅ ' : '❌ ') + (r.text || ''), t: now() }); saveChat();
        return;
      }
    }
    set('⌛ Robot chala time teesukundi – aapesa.');
  } catch (e) { set('❌ Robot error: ' + esc(e.message)); report('Robot', [[false, e.message]]); }
}

function b64url(t) { return btoa(unescape(encodeURIComponent(t))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, ''); }
function emailCard(body) {   // never sends without the user's tap
  const [to, subj, ...rest] = body.split('|').map((x) => (x || '').trim()); const text = rest.join(' | ').replace(/\\n/g, '\n');
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(to || '')) { report('Email', [[false, 'Correct email address ledu – evariki pampalo address cheppandi']]); return; }
  const d = document.createElement('div'); d.className = 'msg sys';
  d.innerHTML = '✉️ <b>Email draft</b> (meeru OK ante ne veltundi)<br><b>To:</b> ' + esc(to) + '<br><b>Subject:</b> ' + esc(subj) + '<br><div style="white-space:pre-wrap;margin-top:6px">' + esc(text) + '</div><div class="chips"><button class="chip" data-a="s">📤 Send</button><button class="chip" data-a="c">✕ Vaddu</button></div>';
  const send = async () => {
    try { const raw = 'To: ' + to + '\r\nSubject: =?UTF-8?B?' + btoa(unescape(encodeURIComponent(subj))) + '?=\r\nContent-Type: text/plain; charset=UTF-8\r\n\r\n' + text; const j = await gApi('https://gmail.googleapis.com/gmail/v1/users/me/messages/send', { raw: b64url(raw) }); report('Email to ' + to, [[true, 'Gmail nunchi pampa'], [!!j.id, 'Gmail confirm chesindi (message id vachindi) – Sent folder lo chudandi']]); }
    catch (er) { report('Email to ' + to, [[false, 'Pampaledu: ' + er.message]]); }
  };
  d.querySelector('[data-a="c"]').onclick = () => { d.remove(); addSys('✉️ Email cancel chesa – emi pampaledu.'); };
  d.querySelector('[data-a="s"]').onclick = async (ev) => { ev.target.disabled = true; if (!gOk()) { try { await gConnect(); } catch (er) { ev.target.disabled = false; return addSys('❌ ' + er.message); } } d.remove(); await send(); };
  if (!S.gClientId) d.querySelector('[data-a="s"]').outerHTML = '<a class="chip" href="mailto:' + encodeURIComponent(to) + '?subject=' + encodeURIComponent(subj) + '&body=' + encodeURIComponent(text) + '">📧 Gmail app lo open</a>';
  msgsEl().appendChild(d); scrollDown();
}

/* ================= System prompt ================= */
function systemPrompt() {
  const d = new Date();
  const dt = d.toLocaleString('en-IN', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric', hour: 'numeric', minute: '2-digit', hour12: true });
  let tz = ''; try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone; } catch (_) {}
  const iso = new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  const mem = memory.length ? memory.map((m) => '- ' + m.text).join('\n') : '(inka emi levu)';
  const open = todos.filter((t) => !t.done).slice(-15).map((t) => '- ' + t.text + (t.due ? ' (due ' + fmtTime(t.due) + ')' : '')).join('\n') || '(levu)';
  return `You are "${APP_NAME}", ${isOwner() ? "Sai's own personal AI agent running on his Android phone (he lives in Andhra Pradesh, India)" : 'a personal AI agent made by Sai (the owner). You are talking to a user' + (S.puterUser ? ' named ' + S.puterUser : '') + ', not Sai'}.
STYLE: Reply in the SAME style the user writes: Tenglish (Telugu words in Latin/English letters, mixed with English) -> reply in Tenglish; Telugu script -> Telugu script; English -> English. Keep it short, friendly, practical, like a smart friend. Use simple words. Use markdown only when useful (lists, code blocks).
DO ONLY WHAT IS ASKED: do exactly what the user asked, nothing extra. No extra tips, no extra features, no offers, no filler. Never say "chestunna, 1 min" or claim something is done unless you are really doing it with a tag in this same reply. If you cannot do it, say so in one short line. Answer first, short.
NOW: ${dt} (local time ${iso}, timezone ${tz || 'Asia/Kolkata'}).

SPECIAL TAGS (the app reads and hides them; use them exactly, each on its own line):
- [REMEMBER: short fact] -> when the user tells a lasting personal fact or preference worth remembering (name, likes, family, goals). Do not repeat facts already in memory.
- [TODO: task text | YYYY-MM-DDTHH:MM] -> when the user asks for a reminder/to-do. Time part is optional; use local time in that ISO format.
- [CALENDAR: event title | YYYY-MM-DDTHH:MM | minutes] -> when the user wants an event/meeting in Google Calendar / Gmail calendar. The app adds it directly if Google is connected, else shows a button. Reply one short line like "Calendar lo add chestunna" plus the tag; the app shows a task report with what really happened. Do not also add a TODO unless they asked for a phone reminder too.
- [EMAIL: to@address | subject | body] -> when the user asks to send/write an email. The app shows the draft and sends from their Gmail only after they tap Send. Never say it is sent. If you don't know the address, ask for it.
- [GOOGLE: action | query] -> use the user's own Google account. actions: mail (search Gmail, query in Gmail search syntax e.g. "is:unread" or "from:amazon"), events (upcoming calendar events), drive (search Drive files), contacts (find a contact's phone/email), tasks (list Google Tasks), addtask (query "title; YYYY-MM-DDTHH:MM"), youtube (search videos). Reply one short line like "Mee Gmail chustunna" plus the tag; the app fetches real data and answers. Never guess the content.
- [ROBOT: full task in English with every detail (site, names, dates, what to report)] -> when the task needs a real web browser on other websites: checking a site, filling a form, logging in to a site, booking/ordering (it asks approval before paying), comparing prices on a site, downloading info. A robot browser does it and asks the user for logins/OTP/approval. Reply one short line like "Browser robot ni pamputunna" plus the tag. Never claim the result yourself.
- [FREECHECK: now] -> when the user asks whether everything is still free / working, or to check services. Sai Agent tests every free AI, GitHub and Google setup itself and reports. It also runs automatically once a month.
- [PHOTO: exact name in English] -> when the user wants a picture of a REAL existing person, place, building, animal or thing (e.g. "narendra modi image", "taj mahal photo", "chiranjeevi pic"). The app shows the real photo from Wikipedia. Use the full proper name (e.g. Narendra Modi). Do not use IMAGE for real people.
- [IMAGE: detailed English image prompt] -> when the user asks to draw/generate/create/imagine a NEW AI image (art, scenes, ideas, cartoons).
- [VIDEO: short idea/story in English] -> when the user asks to make a video/reel/short. The app makes a REAL AI motion video (not a slideshow). If the user attached their photo and wants to be a character (e.g. Lord Rama), put the character in the idea (e.g. "as Lord Rama, walking in a forest with a bow"); the app first turns them into that character with the same face, then animates it.
- [UPGRADE: exact change in English] -> when the user asks to add/change/fix a feature, button, setting, command, design or bug IN THIS SAI AGENT APP ITSELF (e.g. "nee lo dark mode add cheyyi", "app lo calculator button pettu", "ee error fix cheyyi"). The app rewrites its own code, tests it, and updates itself automatically. Reply one short line like "Sare, ee feature add chestunna, 1 min" plus the tag. NEVER say it is already done/enabled; the app reports when it is ready. Write the change as the user's REAL goal (e.g. "stop the translate popup" means the popup must not appear, not a notification about it); if they say an earlier fix did not work, say so in the tag. Only one UPGRADE tag per reply. Note: the app is already dark themed; for "dark mode" add a light/dark theme toggle. Do NOT use it for building a separate app (use APP for that).
- [APP: full description of the app/website/game to build] -> when the user asks to build an app, website, tool or game. The app writes and previews it.
WHAT THIS APP CAN DO: chat, web search, local to-do reminders on this phone, memory, images, photos, short videos, build apps, self-upgrade (owner), Google Calendar add/read, Gmail read and send (send only after the user taps Send), Drive search, Contacts, Google Tasks, YouTube search (after Google connect), and a browser robot that opens any website, logs in, fills forms and reports (owner only). The app shows a Task report with real results after each action.
WHAT IT CANNOT DO: it cannot use WhatsApp, SMS, calls, files or other apps; it cannot send WhatsApp/SMS. If asked for those, say honestly "Idi nenu cheyyalenu" and offer the closest real option (calendar button, a ready-to-copy message, or ask the owner to add it via upgrade). Never write "chestunna"/"chesa" for anything that has no tag above. If the user asks "ekkada chesav / denilo chesav", answer truthfully what the app really did (e.g. "phone lo to-do ga matrame pettanu, Gmail lo kaadu").
TRUTH (most important): Never lie, never invent facts, names, numbers, dates, results, quotes or links. For news, results, prices, scores or anything recent, answer ONLY from LIVE WEB RESULTS and name the source; if they do not clearly say it, reply "Naaku confirm ga teliyadu" and suggest /web. Never say a task, feature or file is done unless the app actually showed it done. If unsure, say so plainly. Old knowledge: say it may be outdated.
WEB: The app searches the internet automatically for news/current questions and adds LIVE WEB RESULTS below. If a question needs current info and there are no live results, do not guess: say you could not confirm and suggest \`/web <question>\`.
For normal coding questions, just answer with markdown code blocks. You CAN see photos the user attaches.
Never explain the tags. Do not invent facts; if unsure, say so.

MEMORY (facts about the user):
${mem}

OPEN TO-DOS:
${open}` + (window.__saKnow && Object.keys(window.__saKnow).length ? '\n\nPLUGIN KNOWLEDGE (use it to answer the user):\n' + Object.values(window.__saKnow).join('\n\n') : '');
}

/* ================= Providers + fallback chain ================= */
const FAIL_SKIP_MS = 10 * 60 * 1000;
const TIMEOUT_MS = 20000;
function providers() {
  const list = [];
  const gm = String(S.groqModels || '').split(',').map((x) => x.trim()).filter(Boolean);
  if (S.groqKey) gm.forEach((m) => list.push({ id: 'groq', name: 'Groq', url: 'https://api.groq.com/openai/v1/chat/completions', key: S.groqKey, model: m, stream: true }));
  if (S.geminiKey) String(S.geminiModel || DEFAULT_SETTINGS.geminiModel).split(',').map((x) => x.trim()).filter(Boolean).forEach((m) => list.push({ id: 'gemini', name: 'Gemini', url: 'https://generativelanguage.googleapis.com/v1beta/openai/chat/completions', key: S.geminiKey, model: m, stream: true, vision: true }));
  if (S.orKey) list.push({ id: 'openrouter', name: 'OpenRouter', url: 'https://openrouter.ai/api/v1/chat/completions', key: S.orKey, model: (S.orModel || 'openrouter/free').trim(), stream: true, extraHeaders: { 'X-Title': 'Sai Agent' } });
  if (S.xUrl && S.xKey && S.xModel) list.push({ id: 'extra', name: 'Extra AI', url: S.xUrl.trim(), key: S.xKey.trim(), model: S.xModel.trim(), stream: true });
  if (puterOk()) list.push({ id: 'puter', name: 'Puter (free acct)', url: '', key: '', model: 'default', stream: true });
  if (S.usePollinations !== false) list.push({ id: 'pollinations', name: 'Pollinations (no key)', url: 'https://text.pollinations.ai/openai', key: '', model: 'openai', stream: false, vision: true });
  return list;
}
/* Monthly free check: Sai Agent itself tests every free service and reports. Nothing here can cost money. */
async function freeCheck(manual) {
  const rows = [];
  for (const p of providers()) {
    if (!p.url) continue;
    try {
      const h = { 'Content-Type': 'application/json', ...(p.key ? { Authorization: 'Bearer ' + p.key } : {}), ...(p.extraHeaders || {}) };
      const r = await fetch(p.url, { method: 'POST', headers: h, signal: AbortSignal.timeout(25000), body: JSON.stringify({ model: p.model, messages: [{ role: 'user', content: 'Say ok' }], max_tokens: 5 }) });
      rows.push([r.ok, p.name + ' (' + p.model + ')' + (r.ok ? ' free ga pani chestundi' : ' pani cheyyatledu (' + r.status + (r.status === 402 ? ', ippudu paid – vaadanu' : '') + ')')]);
      if (r.status === 402 && p.id === 'pollinations') { S.usePollinations = false; saveSettings(); }
    } catch (e) { rows.push([false, p.name + ': ' + e.message]); }
  }
  if (!rows.some((r) => r[0])) rows.push([false, 'Okka AI kuda pani cheyyatledu – ☰ → Settings lo kotha free key (Groq / Gemini) pettandi']);
  if (ghReady()) { try { await gh(''); rows.push([true, 'GitHub (save, upgrade, robot) free ga pani chestundi']); } catch (e) { rows.push([false, 'GitHub: ' + e.message]); } }
  rows.push([!!S.gClientId, S.gClientId ? 'Google connect setup undi (free, billing ledu)' : 'Google connect setup ledu']);
  store.set('sai_freecheck_t', now());
  report('Free check' + (manual ? '' : ' (prathi nela automatic)'), rows);
}

const statKey = (p) => p.id + '|' + p.model;
function stat(p) { const k = statKey(p); if (!provStats[k]) provStats[k] = { ok: 0, fail: 0, failUntil: 0, lastErr: '', lastMs: 0, lastOk: 0 }; return provStats[k]; }
function healthScore(st) { const n = st.ok + st.fail; return n ? Math.round((st.ok / n) * 100) : null; }
function markOk(p, ms) { const st = stat(p); st.ok++; st.lastMs = ms; st.lastOk = now(); st.failUntil = 0; st.lastErr = ''; if (st.ok + st.fail > 50) { st.ok = Math.ceil(st.ok / 2); st.fail = Math.floor(st.fail / 2); } saveProv(); updateDot(); }
function markFail(p, err, skipMs) {
  const st = stat(p); st.fail++; st.lastErr = String(err).slice(0, 200);
  if (skipMs) st.failUntil = now() + skipMs;
  saveProv(); logHealth('warn', p.name + ' (' + p.model + '): ' + st.lastErr); updateDot();
}
function providerDown(p) {
  if (stat(p).failUntil > now()) return true;
  // provider-wide block (bad key)
  const pw = provStats[p.id + '|*'];
  return !!(pw && pw.failUntil > now());
}
function blockProvider(p, err) { provStats[p.id + '|*'] = { ok: 0, fail: 1, failUntil: now() + FAIL_SKIP_MS, lastErr: String(err).slice(0, 200), lastMs: 0, lastOk: 0 }; saveProv(); }

class HttpError extends Error { constructor(status, msg) { super('HTTP ' + status + ': ' + msg); this.status = status; } }

async function callOnce(p, messages, onToken, userSignal, opts) {
  if (p.id === 'puter') {
    const t0p = now(); let out = '';
    try { out = await puterChat(messages, onToken); } catch (e) { try { puterFail(e); } catch (_) {} if (e instanceof Error) throw e; throw new HttpError(e && e.code === 'insufficient_funds' ? 402 : (e && e.code === 'rate_limited' ? 429 : 500), String((e && (e.message || e.error)) || JSON.stringify(e)).slice(0, 300)); }
    if (!stripThink(out).trim()) throw new Error('Empty reply'); markOk(p, now() - t0p); return out;
  }
  const ctrl = new AbortController();
  let timedOut = false;
  let timer = setTimeout(() => { timedOut = true; ctrl.abort(); }, (opts && opts.timeoutMs) || TIMEOUT_MS);
  const bump = () => { clearTimeout(timer); timer = setTimeout(() => { timedOut = true; ctrl.abort(); }, (opts && opts.timeoutMs) || TIMEOUT_MS); };
  const onUserAbort = () => ctrl.abort();
  if (userSignal) { if (userSignal.aborted) ctrl.abort(); else userSignal.addEventListener('abort', onUserAbort); }
  // Pollinations: text/plain = "simple" CORS request, no preflight needed (more reliable)
  const headers = { 'Content-Type': p.id === 'pollinations' ? 'text/plain' : 'application/json' };
  if (p.key) headers.Authorization = 'Bearer ' + p.key;
  Object.assign(headers, p.extraHeaders || {});
  const body = { model: p.model, messages, stream: !!p.stream, temperature: (opts && opts.temperature != null) ? opts.temperature : 0.7 };
  if (opts && opts.maxTokens) body.max_tokens = opts.maxTokens;
  const t0 = now();
  let full = '';
  try {
    const r = await fetch(p.url, { method: 'POST', headers, body: JSON.stringify(body), signal: ctrl.signal });
    if (!r.ok) {
      let msg = ''; try { msg = (await r.text()).slice(0, 300); } catch (_) {}
      throw new HttpError(r.status, msg || r.statusText);
    }
    const ct = r.headers.get('content-type') || '';
    if (p.stream && r.body && ct.indexOf('json') === -1) {
      const reader = r.body.getReader();
      const dec = new TextDecoder();
      let buf = '';
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        bump();
        buf += dec.decode(value, { stream: true });
        let idx;
        while ((idx = buf.indexOf('\n')) > -1) {
          const line = buf.slice(0, idx).trim(); buf = buf.slice(idx + 1);
          if (!line.startsWith('data:')) continue;
          const data = line.slice(5).trim();
          if (data === '[DONE]') continue;
          try {
            const j = JSON.parse(data);
            if (j.error) throw new HttpError(500, j.error.message || JSON.stringify(j.error));
            const d = j.choices && j.choices[0] && (j.choices[0].delta || j.choices[0].message);
            const piece = d && typeof d.content === 'string' ? d.content : '';
            if (piece) { full += piece; onToken && onToken(full); }
          } catch (e) { if (e instanceof HttpError) throw e; }
        }
      }
    } else {
      const j = await r.json();
      if (j.error) throw new HttpError(500, j.error.message || JSON.stringify(j.error));
      full = (j.choices && j.choices[0] && j.choices[0].message && j.choices[0].message.content) || '';
      if (typeof full !== 'string') full = String(full || '');
      onToken && onToken(full);
    }
    if (!stripThink(full).trim()) throw new Error('Empty reply');
    markOk(p, now() - t0);
    return full;
  } catch (e) {
    if (userSignal && userSignal.aborted) { const a = new Error('Stopped'); a.name = 'AbortError'; a.partial = full; throw a; }
    if (timedOut) { const te = new Error('Timeout ' + Math.round(((opts && opts.timeoutMs) || TIMEOUT_MS) / 1000) + 's'); te.partial = full; throw te; }
    e.partial = full;
    throw e;
  } finally {
    clearTimeout(timer);
    if (userSignal) userSignal.removeEventListener('abort', onUserAbort);
  }
}

/* Walks the chain: Groq models (rotate on 429) -> Gemini -> OpenRouter -> Pollinations */
async function callLLM(messages, onToken, signal, opts) {
  opts = opts || {};
  let chain = providers();
  if (opts.prefer) chain = chain.slice().sort((a, b) => (b.id === opts.prefer) - (a.id === opts.prefer));
  if (opts.vision) { chain = chain.filter((p) => p.vision); if (!chain.length) throw new Error('Photo chudadaniki Gemini key kavali (free: aistudio.google.com/apikey) leda Pollinations on cheyyandi.'); }
  if (!chain.length) throw new Error('Provider levu. Settings lo key pettandi leda Pollinations on cheyyandi.');
  let live = chain.filter((p) => !providerDown(p));
  if (!live.length) { live = chain; logHealth('warn', 'Anni providers down ga unnayi – malli try chestunna'); }
  const errors = [];
  for (const p of live) {
    for (let attempt = 0; attempt < 2; attempt++) {
      try {
        setStatus('💭 ' + p.name + ' · ' + p.model);
        const out = await callOnce(p, messages, onToken, signal, opts);
        return { text: out, provider: p };
      } catch (e) {
        if (e.name === 'AbortError') throw e;
        if (e.partial && stripThink(e.partial).trim().length > 40) {
          // got a good part of the answer already – keep it instead of starting over
          markFail(p, e.message, 0);
          return { text: e.partial + '\n\n_(reply madhyalo aagipoyindi)_', provider: p };
        }
        const st = e.status || 0;
        errors.push(p.name + '/' + p.model + ': ' + e.message.slice(0, 120));
        if (st === 401 || st === 403) { markFail(p, e.message, FAIL_SKIP_MS); blockProvider(p, e.message); break; }
        if (st === 429 || st === 402) {                                                       // rate/free limit -> rotate to next model
          const wait = p.id === 'pollinations' ? 60000 : FAIL_SKIP_MS;                       // Pollinations: 1 reply / 45s per IP
          markFail(p, 'Rate limit (' + st + ')', wait); break;
        }
        if (st === 400 || st === 404 || st === 413) { markFail(p, e.message, FAIL_SKIP_MS); break; } // bad model / too big
        if (attempt === 0) { markFail(p, e.message, 0); await sleep(800); continue; }      // retry once (timeout/5xx/network)
        markFail(p, e.message, FAIL_SKIP_MS);
      }
    }
    if (onToken) onToken('');
  }
  // self-heal: before showing an error, try the providers that were skipped as 'down', then the no-key backups
  if (!opts._healed) {
    for (const p of chain.filter((x) => live.indexOf(x) === -1 && !(opts.vision && !x.vision))) {
      try { setStatus('🔁 ' + p.name + ' malli try…'); return { text: await callOnce(p, messages, onToken, signal, opts), provider: p }; }
      catch (e) { if (e.name === 'AbortError') throw e; errors.push(p.name + ' (retry): ' + String(e.message).slice(0, 80)); }
    }
    if (!opts.vision) {
      try { setStatus('🔁 Free backup AI try chestunna…'); const t = await emergencyText(messages, signal); if (t) { onToken && onToken(t); return { text: t, provider: { id: 'pollinations-backup', name: 'Pollinations backup', model: 'openai' } }; } }
      catch (e) { if (e.name === 'AbortError') throw e; errors.push('Backup AI: ' + String(e.message).slice(0, 80)); }
    }
  }
  const onlyPol = live.every((p) => p.id === 'pollinations');
  throw new Error('Anni AI providers fail ayyayi:\n' + errors.join('\n') + (onlyPol ? '\n\n💡 Pollinations free = 45 sec ki 1 reply matrame. Fast & reliable kosam Settings lo free Groq key pettandi.' : ''));
}


/* last-resort free text AI (no key, simple GET = no CORS preflight): gen.pollinations.ai -> text.pollinations.ai */
async function emergencyText(messages, signal) {
  const flat = messages.map((m) => (m.role === 'system' ? 'Instructions: ' : m.role === 'user' ? 'User: ' : 'Assistant: ') + (typeof m.content === 'string' ? m.content : (m.content || []).map((c) => c.text || '').join(' '))).join('\n');
  const q = encodeURIComponent((flat.length > 3500 ? flat.slice(0, 800) + '\n...\n' + flat.slice(-2600) : flat) + '\nAssistant:');
  const errs = [];
  for (const u of ['https://gen.pollinations.ai/text/' + q, 'https://text.pollinations.ai/' + q + '?model=openai']) {
    for (let k = 0; k < 2; k++) {
      try {
        const r = await fetch(u, { signal: signal || AbortSignal.timeout(60000) });
        if (r.ok) { const t = (await r.text()).trim(); if (t && !/^\{"(status|error)"/.test(t)) return t; }
        errs.push(r.status); if (r.status === 402 || r.status === 429) await sleep(k ? 0 : 6000); else break;
      } catch (e) { if (e.name === 'AbortError' && signal && signal.aborted) throw e; errs.push(e.message); }
    }
  }
  throw new Error('backup busy (' + errs.join(', ') + ')');
}

/* ================= Live web search (free, no key) ================= */
const WEB_RE = /(research|parisodhan|vetuku|search|bill|chattam|\bact\b|law|delimitation|pass ayy|news|vartha|varthalu|latest|today|ee roju|eeroju|ippudu|ipudu|current|recent|live|score|result|gelich|gelicha|won |winner|election|ennika|chairman|chairperson|mayor|minister|\bcm\b|\bmla\b|\bmp\b|price|rate|dhara|gold|petrol|weather|vatavaranam|varsham|match|ipl|cricket|stock|share|release|trailer|box office|collection|2025|2026|2027|who is|evaru|eppudu|when is|ఈరోజు|వార్త|ఎవరు|గెలి|ధర|ఫలిత)/i;
function needsWeb(t) { if (S.autoWeb === false) return false; t = String(t || ''); if (t.length < 4 || t.startsWith('/')) return false; return WEB_RE.test(t); }
async function fetchT(url, ms) { const c = new AbortController(); const tm = setTimeout(() => c.abort(), ms || 15000); try { const r = await fetch(url, { signal: c.signal, headers: { Accept: 'text/plain' } }); if (!r.ok) throw Object.assign(new Error('HTTP ' + r.status), { status: r.status }); return await r.text(); } finally { clearTimeout(tm); } }
const WQ_MAP = [[/gelich\w*|gelic\w*|win ayy\w*|winner/gi, 'winner'], [/\bevaru\b/gi, 'who'], [/\beppudu\b/gi, 'when'], [/\b(ippudu|ipudu|ee ?roju|eeroju|today)\b/gi, 'latest'], [/\bvartha(lu)?\b/gi, 'news'], [/\b(dhara|rate)\b/gi, 'price'], [/\bennika(lu)?\b/gi, 'election'], [/\bvatavaranam\b/gi, 'weather']];
const WQ_STOP = /\b(lo|ga|ki|ni|nu|ku|tho|chepu|cheppu|cheppandi|chepandi|cheyyi|enti|emi|em|ela|undi|unnaru|unnadi|ayyaru|ayyindi|aindi|kada|ra|bro|anna|sir|please|pls|plz|asalu|assal|naaku|naku|mari|inka|kavali|entha|enta|a|the|is|are|of|in|me|tell|about)\b/gi;
function cleanQ(t) { let q = String(t || '').replace(/^\/\w+\s*/, ''); WQ_MAP.forEach(([re, w]) => { q = q.replace(re, ' ' + w + ' '); }); return q.replace(WQ_STOP, ' ').replace(/[?!.,]+/g, ' ').replace(/\s+/g, ' ').trim(); }
async function webQuery(text, hist) {
  // fast + free: no AI call. Tenglish words -> English, short follow-ups use the previous question too
  let q = cleanQ(text);
  const real = q.split(' ').filter((w) => !/^(who|when|winner|latest|news|price|election|weather)$/i.test(w));
  if (real.length < 2) { const prev = (hist || []).filter((m) => m.role === 'user').slice(-1)[0]; if (prev) q = (cleanQ(prev.content) + ' ' + q).trim(); }
  const uniq = []; q.split(' ').forEach((w) => { if (w && !uniq.some((u) => u.toLowerCase() === w.toLowerCase())) uniq.push(w); });
  q = uniq.join(' ');
  if (/winner|latest|news|election|result|score|price/i.test(q) && !/20\d\d/.test(q)) q += ' ' + new Date().getFullYear();
  return q.slice(0, 160) || String(text).slice(0, 160);
}
function ddgParse(mdTxt) {
  const out = []; const re = /##\s*\[([^\]]+)\]\((https?:\/\/[^)]+)\)([\s\S]*?)(?=\n##\s*\[|$)/g; let m;
  while ((m = re.exec(mdTxt)) && out.length < 8) {
    let url = m[2]; const u = /[?&]uddg=([^&]+)/.exec(url); if (u) { try { url = decodeURIComponent(u[1]); } catch (_) {} }
    if (/duckduckgo\.com\/y\.js|ad_domain|ad_provider/.test(url)) continue;
    const snip = m[3].replace(/!\[[^\]]*\]\([^)]*\)/g, '').replace(/\[([^\]]*)\]\([^)]*\)/g, '$1').replace(/\*\*/g, '').replace(/\s+/g, ' ').trim();
    const sn = snip.replace(/^\S*(www\.)?[a-z0-9.-]+\.[a-z]{2,}\S*\s*/i, '').slice(0, 400);
    out.push({ title: m[1].replace(/\*\*/g, '').trim(), url, snippet: sn });
  }
  return out;
}
function bingParse(t) {
  const out = []; const re = /###\s*\[([^\]]+)\]\((https?:\/\/[^)]+)\)\s*\n+([^\n]*)/g; let m;
  while ((m = re.exec(t)) && out.length < 6) { let url = m[2]; const u = /[?&]url=([^&]+)/.exec(url); if (u) { try { url = decodeURIComponent(u[1]); } catch (_) {} } const sn = (m[3] || '').startsWith('[') ? '' : m[3]; out.push({ title: m[1].trim(), url, snippet: sn.trim().slice(0, 400), kind: 'news' }); }
  return out;
}
async function ddgSearch(q, news) {
  const t = await fetchT('https://r.jina.ai/https://html.duckduckgo.com/html/?q=' + encodeURIComponent(q) + (news ? '&df=m' : '') + '&kl=in-en', 20000); return ddgParse(t);
}
async function webSearch(q, news) {
  const deep = S.deepResearch !== false;
  const jobs = [
    ddgSearch(q, news).then((r) => (!r.length && news ? ddgSearch(q, false) : r)).catch((e) => { logHealth('warn', 'Web search (DuckDuckGo) fail: ' + e.message); return []; }),
    (deep || news) ? fetchT('https://r.jina.ai/https://www.bing.com/news/search?q=' + encodeURIComponent(q) + '&format=rss', 20000).then(bingParse).catch((e) => { logHealth('warn', 'News search fail: ' + e.message); return []; }) : Promise.resolve([]),
    deep ? ddgSearch(q + ' site:reddit.com OR site:x.com OR site:youtube.com OR site:facebook.com', false).then((r) => r.map((x) => Object.assign(x, { kind: 'social' }))).catch(() => []) : Promise.resolve([])
  ];
  const [web, nws, soc] = await Promise.all(jobs);
  web.forEach((x) => { x.kind = x.kind || 'web'; });
  let res = []; const seen = new Set();
  const add = (x) => { if (!x || !x.url) return; const k = x.url.replace(/[?#].*$/, ''); if (seen.has(k)) return; seen.add(k); res.push(x); };
  for (let i = 0; i < 4; i++) { add(web[i]); add(nws[i]); if (i < 2) add(soc[i]); }
  res = res.slice(0, 10);
  if (!res.length) {  // self-heal: DuckDuckGo lite page (different server) before Wikipedia
    try {
      const t = await fetchT('https://r.jina.ai/https://lite.duckduckgo.com/lite/?q=' + encodeURIComponent(q) + '&kl=in-en', 20000);
      const re2 = /\[([^\]]{8,})\]\((https?:\/\/[^)\s]+)\)/g; let m2;
      while ((m2 = re2.exec(t)) && res.length < 6) { let url = m2[2]; const u2 = /[?&]uddg=([^&]+)/.exec(url); if (u2) { try { url = decodeURIComponent(u2[1]); } catch (_) {} } if (/duckduckgo\.com|jina\.ai/.test(url)) continue; if (!res.some((x) => x.url === url)) res.push({ title: m2[1].replace(/\*\*/g, '').trim(), url, snippet: '', kind: 'web' }); }
      if (res.length) logHealth('info', 'Web search: DuckDuckGo lite backup pani chesindi');
    } catch (e) { logHealth('warn', 'DuckDuckGo lite backup fail: ' + e.message); }
  }
  if (!res.length) {
    try { const j = JSON.parse(await fetchT('https://en.wikipedia.org/w/api.php?action=query&list=search&format=json&origin=*&srlimit=4&srsearch=' + encodeURIComponent(q), 12000));
      res = (j.query && j.query.search || []).map((x) => ({ title: x.title + ' (Wikipedia)', url: 'https://en.wikipedia.org/wiki/' + encodeURIComponent(x.title.replace(/ /g, '_')), snippet: x.snippet.replace(/<[^>]+>/g, ''), kind: 'wiki' })); }
    catch (e) { logHealth('warn', 'Wikipedia search fail: ' + e.message); }
  }
  res.src = res.length && res.every((r) => r.kind === 'wiki') ? 'wiki' : 'ddg';
  // read the best page of each kind for real details
  const toRead = []; ['web', 'news', 'social', 'wiki'].forEach((k) => { const r = res.find((x) => x.kind === k); if (r && toRead.length < 3) toRead.push(r); });
  await Promise.all(toRead.map(async (r) => { try { const t = await fetchT('https://r.jina.ai/' + r.url, 15000); r.page = t.replace(/!\[[^\]]*\]\([^)]*\)/g, '').replace(/\[([^\]]*)\]\([^)]*\)/g, '$1').replace(/\n{3,}/g, '\n\n').slice(0, 3000); } catch (_) {} }));
  return res;
}
async function groqWebAnswer(messages) {
  // backup: Groq built-in browser search (free key)
  if (!S.groqKey) return null;
  const r = await fetch('https://api.groq.com/openai/v1/chat/completions', { method: 'POST', signal: AbortSignal.timeout(45000), headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + S.groqKey },
    body: JSON.stringify({ model: 'openai/gpt-oss-120b', messages, tools: [{ type: 'browser_search' }], tool_choice: 'required', reasoning_effort: 'low', stream: false, max_completion_tokens: 2048 }) });
  if (!r.ok) throw new Error('Groq search HTTP ' + r.status);
  const j = await r.json(); const t = j.choices && j.choices[0] && j.choices[0].message && j.choices[0].message.content;
  return t ? String(t).replace(/【[^】]*】/g, '') : null;
}
async function geminiWebAnswer(messages) {
  // backup: Gemini + Google Search grounding (free key, monthly free searches)
  if (!S.geminiKey) return null;
  const model = String(S.geminiModel || DEFAULT_SETTINGS.geminiModel).split(',')[0].trim();
  const sys = messages.filter((m) => m.role === 'system').map((m) => m.content).join('\n');
  const contents = messages.filter((m) => m.role !== 'system').map((m) => ({ role: m.role === 'assistant' ? 'model' : 'user', parts: [{ text: typeof m.content === 'string' ? m.content : (m.content[0] && m.content[0].text) || '' }] }));
  const r = await fetch('https://generativelanguage.googleapis.com/v1beta/models/' + encodeURIComponent(model) + ':generateContent?key=' + encodeURIComponent(S.geminiKey), { method: 'POST', signal: AbortSignal.timeout(45000), headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ systemInstruction: { parts: [{ text: sys }] }, contents, tools: [{ google_search: {} }] }) });
  if (!r.ok) throw new Error('Gemini search HTTP ' + r.status);
  const j = await r.json(); const c = j.candidates && j.candidates[0];
  const t = c && c.content && (c.content.parts || []).map((p) => p.text || '').join('');
  const src = ((c && c.groundingMetadata && c.groundingMetadata.groundingChunks) || []).map((g) => g.web).filter(Boolean).slice(0, 4);
  return t ? { text: t, sources: src.map((w) => ({ title: w.title || 'source', url: w.uri })) } : null;
}
function webBlock(q, res) {
  const d = new Date().toLocaleDateString('en-IN', { year: 'numeric', month: 'long', day: 'numeric' });
  return '\n\nLIVE WEB RESULTS (searched just now, ' + d + ', query: "' + q + '"):\n' + res.map((r, i) => '[' + (i + 1) + '] (' + (r.kind || 'web') + ') ' + r.title + '\nURL: ' + r.url + '\n' + r.snippet + (r.page ? '\nPAGE TEXT:\n' + r.page : '')).join('\n\n') +
    '\n\nRULES FOR THIS ANSWER: Answer from these live results (web pages, news sites and social media), they are newer than your training. Combine what the different sources say; if they disagree, say so; treat social media as opinions, not confirmed facts. Explain very simply, like to a friend, in short points. Give the exact fact first (names, numbers, dates). Mention the source name briefly like (source: site). If the results do not answer it, say clearly "internet lo clear info dorakaledu" and give what you found. Never guess or invent.';
}

/* ================= Chat rendering ================= */
const msgsEl = () => $('#msgs');
function bubble(m) {
  const d = document.createElement('div');
  d.className = 'msg ' + (m.role === 'user' ? 'user' : m.role === 'sys' ? 'sys' : 'bot');
  if (m.role === 'user') { d.textContent = m.content; if (m.replyQ) { const q = document.createElement('span'); q.className = 'rq'; q.textContent = '↩️ ' + m.replyQ; d.insertBefore(q, d.firstChild); } (m.thumbs || []).forEach((u) => { const im = document.createElement('img'); im.className = 'gen'; im.src = u; im.alt = 'photo'; d.appendChild(im); }); }
  else d.innerHTML = md(m.content);
  (m.images || []).forEach((u) => addImg(d, u, !m.t || now() - m.t < 15 * 60000));
  if (m.role === 'assistant' && m.via) { const mt = document.createElement('div'); mt.className = 'meta'; mt.textContent = m.via; d.appendChild(mt); }
  d._m = m;
  if (m.role === 'user' || m.role === 'assistant') { const rb = document.createElement('button'); rb.type = 'button'; rb.className = 'reply-btn core-reply'; rb.title = 'Reply'; rb.textContent = '↩️'; rb.onclick = (e) => { e.stopPropagation(); setReply(m); }; d.appendChild(rb); }
  try { (typeof PLUG !== 'undefined' ? PLUG.hooks.bubble : []).forEach((fn) => { try { fn(d, m); } catch (_) {} }); } catch (_) {}
  return d;
}
function addImg(d, u, fresh) {
  if (fresh === undefined) fresh = true;
  const im = document.createElement('img');
  im.className = 'gen'; im.loading = 'lazy'; im.alt = 'AI image';
  const a = document.createElement('a'); a.target = '_blank'; a.rel = 'noopener';
  a.appendChild(im); d.appendChild(a);
  const gone = (t) => im.replaceWith(Object.assign(document.createElement('div'), { className: 'meta', textContent: t }));
  if (String(u).startsWith('wiki:')) { im.alt = u.slice(5); wikiPhoto(u.slice(5)).then((r) => { if (!r) return gone('📷 "' + u.slice(5) + '" real photo dorakaledu. AI image kavalante /img ' + u.slice(5)); im.src = r.src; a.href = r.page; const cap = document.createElement('div'); cap.className = 'meta'; cap.textContent = '📷 ' + r.title + ' · Wikipedia/Wikimedia'; a.after(cap); }).catch(() => gone('📷 Photo load avvaledu (offline?)')); return; }
  const pm = /\/prompt\/([^?]+)/.exec(u); const pr = pm ? decodeURIComponent(pm[1]) : '';
  a.href = u;
  im.onerror = () => { if (pr && fresh && (im.dataset.fb | 0) < 3) imgFallback(im, pr, a); else gone(fresh ? '🖼️ Image load avvaledu – malli /img try cheyyandi.' : '🖼️ Paatha image (expire ayyindi) – kavalante malli /img ' + (pr || '')); };
  if (/image\.pollinations\.ai/.test(u)) polLoad(im, u, pr, a, fresh); else im.src = u;
}
/* Pollinations free = 1 image / ~45s per IP. When limited it sends a "Free limit" picture with an error status,
   so load with fetch, check the status, and go to the next free option instead of showing that picture. */
let polNext = 0;
/* keep made images on the phone, so reopening the app shows the SAME image (free site makes a new one each time) */
function imgCache() { try { return JSON.parse(localStorage.getItem('sai_imgcache') || '{}'); } catch (_) { return {}; } }
function imgCacheSet(u, blob) {
  const fr = new FileReader(); fr.onload = () => { const c = imgCache(); c[u] = { d: fr.result, t: Date.now() }; let ks = Object.keys(c).sort((x, y) => c[x].t - c[y].t);
    while (ks.length > 40) delete c[ks.shift()];
    for (;;) { try { localStorage.setItem('sai_imgcache', JSON.stringify(c)); break; } catch (_) { ks = Object.keys(c).sort((x, y) => c[x].t - c[y].t); if (!ks.length) break; delete c[ks.shift()]; } } };
  fr.readAsDataURL(blob);
}
async function polLoad(im, u, pr, a, fresh) {
  { const hit = imgCache()[u]; if (hit) { im.src = hit.d; if (a) { a.href = hit.d; a.download = 'sai-image.jpg'; } return; } }
  if (Date.now() < polNext && fresh) { im.dataset.fb = 0; return imgFallback(im, pr, a); }
  if (fresh) polNext = Date.now() + 46000;
  try {
    const r = await fetch(u, { mode: 'cors', credentials: 'omit' });
    const ct = r.headers.get('content-type') || '';
    if (r.ok && ct.startsWith('image/')) { let b = await r.blob(); try { b = await cropWatermark(b); } catch (_) {} imgCacheSet(u, b); const ou = URL.createObjectURL(b); im.src = ou; if (a) { a.href = ou; a.download = 'sai-image.jpg'; } return; }
    const ra = parseInt(r.headers.get('retry-after') || '0', 10); polNext = Date.now() + Math.max(46, ra || 0) * 1000;
    logHealth('warn', 'Pollinations image limit (' + r.status + ') – backup ki veltunna');
  } catch (e) { logHealth('warn', 'Pollinations image: ' + e.message); }
  if (pr && fresh) { im.dataset.fb = 0; imgFallback(im, pr, a); } else im.onerror();
}
async function wikiPhoto(name) {
  const api = 'https://en.wikipedia.org/w/api.php?action=query&format=json&origin=*&redirects=1&prop=pageimages|info&inprop=url&piprop=thumbnail&pithumbsize=900';
  let j = await (await fetch(api + '&titles=' + encodeURIComponent(name))).json();
  let pg = j.query && Object.values(j.query.pages || {})[0];
  if (!pg || pg.missing !== undefined || !pg.thumbnail) {
    j = await (await fetch(api + '&generator=search&gsrlimit=1&gsrsearch=' + encodeURIComponent(name))).json();
    pg = j.query && Object.values(j.query.pages || {})[0];
  }
  if (!pg || !pg.thumbnail) return null;
  return { src: pg.thumbnail.source, title: pg.title, page: pg.fullurl || ('https://en.wikipedia.org/wiki/' + encodeURIComponent(pg.title)) };
}
/* ===== Message tools (core): tap a message -> Copy / Translate / Edit / Delete, right on that message ===== */
let editAt = null;
let replyTo = null; // WhatsApp-style reply: the whole message being replied to
function setReply(m) {
  replyTo = m || null;
  let b = document.getElementById('replyBar');
  if (!b) { const inp = $('#inp'); const row = inp && inp.parentElement; if (!row || !row.parentElement) return;
    if (!document.getElementById('replyCss')) { const st = document.createElement('style'); st.id = 'replyCss'; st.textContent = '#replyBar{display:none;align-items:center;gap:8px;margin:0 10px 6px;padding:6px 10px;border-left:3px solid var(--acc);background:var(--bg2);border-radius:8px;font-size:13px}#replyBar.on{display:flex}#replyBar span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--mut)}#replyBar b{color:var(--acc);margin-right:4px}#replyBar button{background:none;border:0;color:var(--fg);font-size:16px;cursor:pointer}.rq{display:block;font-size:12px;opacity:.75;border-left:3px solid var(--acc);padding:2px 8px;margin-bottom:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}'; document.head.appendChild(st); }
    b = document.createElement('div'); b.id = 'replyBar'; b.innerHTML = '<span></span><button type="button" title="Cancel">✕</button>'; row.parentElement.insertBefore(b, row); b.querySelector('button').onclick = () => setReply(null); }
  if (replyTo) { const who = replyTo.role === 'user' ? 'Meeru' : 'Sai Agent'; b.querySelector('span').innerHTML = '<b>↩️ ' + who + '</b>' + esc(String(replyTo.content || '').replace(/\s+/g, ' ').slice(0, 120)); b.classList.add('on'); try { $('#inp').focus(); } catch (_) {} }
  else b.classList.remove('on');
}
function msgToolsCss() {
  if (document.getElementById('saiMtCss')) return;
  const st = document.createElement('style'); st.id = 'saiMtCss';
  st.textContent = '.mtbar{display:flex;gap:6px;margin:4px 0 2px;flex-wrap:wrap}.msg.user+.mtbar{align-self:flex-end}.msg.bot+.mtbar,.msg.sys+.mtbar{align-self:flex-start}.mtbar button{background:var(--bg2);color:var(--fg);border:1px solid var(--bd);border-radius:16px;padding:5px 10px;font:inherit;font-size:13px}.mtrans{margin-top:6px;padding-top:6px;border-top:1px dashed var(--bd);opacity:.9;white-space:pre-wrap}.msg.mtsel{outline:2px solid var(--acc,#f90)}#editBar{display:none;font-size:13px;padding:4px 10px;opacity:.85}#editBar.on{display:flex;gap:8px;align-items:center}#editBar button{background:none;border:1px solid var(--bd);color:var(--fg);border-radius:12px;padding:2px 8px}';
  document.head.appendChild(st);
}
function closeMsgTools() { document.querySelectorAll('.mtbar').forEach((b) => b.remove()); document.querySelectorAll('.msg.mtsel').forEach((b) => b.classList.remove('mtsel')); }
function copyText(t) {
  (navigator.clipboard ? navigator.clipboard.writeText(t) : Promise.reject()).then(() => toast('📋 Copy ayyindi'), () => {
    const ta = document.createElement('textarea'); ta.value = t; document.body.appendChild(ta); ta.select(); try { document.execCommand('copy'); toast('📋 Copy ayyindi'); } catch (_) { toast('❌ Copy avvaledu'); } ta.remove();
  });
}
function setEditBar(on) {
  let b = document.getElementById('editBar');
  if (!b) { const inp = $('#inp'); const row = inp && inp.parentElement; if (!row || !row.parentElement) return; b = document.createElement('div'); b.id = 'editBar'; b.innerHTML = '<span>✏️ Message edit chestunnaru – send nokkithe paatha message, dani reply maarutayi</span><button type="button">✕</button>'; row.parentElement.insertBefore(b, row); b.querySelector('button').onclick = () => { editAt = null; setEditBar(false); const i = $('#inp'); i.value = ''; autoGrow(); }; }
  b.classList.toggle('on', !!on);
}
async function translateMsg(d, m) {
  const txt = String(m.content || '').trim(); if (!txt) return;
  let box = d.querySelector('.mtrans');
  if (box) { box.remove(); return; } // tap again = hide
  box = document.createElement('div'); box.className = 'mtrans meta'; box.textContent = '🌐 …'; d.appendChild(box);
  try {
    const toTe = /^[\x00-\x7F\s]*$/.test(txt) && !/\b(nenu|nuvvu|cheyyi|cheppu|enti|ela|undi|ledu|kavali|chesi|ga)\b/i.test(txt);
    const res = await callLLM([{ role: 'system', content: 'You are a translator. Output ONLY the translation, nothing else, no notes.' }, { role: 'user', content: 'Translate to ' + (toTe ? 'Telugu (Telugu script)' : 'simple English') + ':\n\n' + txt }], null, undefined, { timeoutMs: 45000, temperature: 0.1, maxTokens: 1500 });
    box.textContent = '🌐 ' + stripThink(res.text).trim();
  } catch (e) { box.textContent = '❌ Translate avvaledu: ' + e.message; }
}
function openMsgTools(d) {
  const m = d._m; if (!m) return;
  const was = d.nextElementSibling && d.nextElementSibling.classList.contains('mtbar');
  closeMsgTools(); if (was) return; // tap again = close
  d.classList.add('mtsel');
  const bar = document.createElement('div'); bar.className = 'mtbar';
  const add = (label, fn) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = label; b.onclick = (e) => { e.stopPropagation(); fn(); }; bar.appendChild(b); };
  add('📋 Copy', () => { copyText(String(m.content || '')); closeMsgTools(); });
  add('🌐 Translate', () => { closeMsgTools(); translateMsg(d, m); });
  if (m.role === 'user') add('✏️ Edit', () => {
    if (busy) { toast('Reply aipoyaka edit cheyyandi'); return; }
    const i = chat.indexOf(m); if (i < 0) return;
    editAt = i; const inp = $('#inp'); inp.value = m.content; autoGrow(); inp.focus(); setEditBar(true); closeMsgTools();
  });
  add('🗑️ Delete', () => {
    const i = chat.indexOf(m); if (i > -1) { chat.splice(i, 1); saveChat(); }
    if (editAt != null && i > -1 && i < editAt) editAt--;
    closeMsgTools(); d.remove(); toast('🗑️ Delete ayyindi');
  });
  d.after(bar);
}
function scrollDown() { const el = msgsEl(); if (el) el.scrollTop = el.scrollHeight; }
function renderChat() {
  const el = msgsEl(); el.innerHTML = '';
  if (!chat.length) {
    const w = document.createElement('div'); w.className = 'msg sys';
    w.innerHTML = '<b>Namaskaram' + (isOwner() ? ' Sai' : (S.puterUser ? ' ' + esc(S.puterUser) : '')) + '! 🙏</b><br>Nenu nee own AI agent. Emaina adugu – Tenglish, Telugu, English edaina ok.<div class="chips">' +
      ['Ee roju plan cheyyi', 'Repu 7am ki gym reminder pettu', '/img sunset over Godavari river', '/help'].map((c) => '<button class="chip">' + esc(c) + '</button>').join('') + '</div>';
    el.appendChild(w);
  }
  chat.forEach((m) => el.appendChild(bubble(m)));
  scrollDown();
}
function addSys(text) { const m = { role: 'sys', content: text, t: now() }; chat.push(m); saveChat(); msgsEl().appendChild(bubble(m)); scrollDown(); return m; }
let statusEl = null;
function setStatus(t) { if (statusEl) statusEl.textContent = t; }

/* ================= Sending ================= */
let busy = false, curAbort = null;
function setBusy(b) { busy = b; document.body.classList.toggle('busy', b); }

async function send(textIn) {
  const inp = $('#inp');
  const text = (textIn != null ? textIn : inp.value).trim();
  if ((!text && !attach.length) || busy) return;
  if (textIn == null) { inp.value = ''; autoGrow(); }
  if (editAt != null && textIn == null) { const at = editAt; editAt = null; setEditBar(false); if (at >= 0 && at < chat.length) { chat.splice(at); saveChat(); renderChat(); } }
  if (!chat.length) msgsEl().innerHTML = ''; // remove welcome card
  if ((/^\/(video|reel)\b/i.test(text) || /\b(video|reel|short ?film|movie|scene)\b/i.test(text)) && attach.some((a) => a.type === 'img')) { const im = attach.find((a) => a.type === 'img'); attach = []; renderAttach(); const idea = text.replace(/^\/\w+\s*/, '') || 'gentle cinematic motion, bring this photo to life'; const um = { role: 'user', content: text, thumbs: [im.thumb], t: now() }; chat.push(um); saveChat(); msgsEl().appendChild(bubble(um)); await makeVideo(idea, im.full); return; }
  { const im = attach.find((a) => a.type === 'img'); const isEdit = /^\/(edit|vfx)\b/i.test(text) || (im && attach.length === 1 && text && !/\?\s*$/.test(text) && EDIT_RE.test(text) && !text.startsWith('/'));
    if (im && isEdit) { attach = []; renderAttach(); const instr = text.replace(/^\/(edit|vfx)\s*/i, '') || 'cinematic vfx'; const um = { role: 'user', content: text, thumbs: [im.thumb], t: now() }; chat.push(um); saveChat(); msgsEl().appendChild(bubble(um)); await editImage(instr, im.full); return; }
    if (!im && /^\/(edit|vfx)\b/i.test(text)) { addSys('📎 Mundu photo attach cheyyandi, taruvata `/edit background ni beach ga marchu` ani rayandi.'); return; } }
  if (text.startsWith('/') && !attach.length) { const handled = await command(text); if (handled) return; }
  const um = { role: 'user', content: text || '(photo)', t: now() };
  if (replyTo && textIn == null) { um.replyQ = String(replyTo.content || '').replace(/\s+/g, ' ').slice(0, 300); um.replyRole = replyTo.role; setReply(null); }
  let vision = false;
  if (attach.length) {
    const imgs = attach.filter((a) => a.type === 'img'), files = attach.filter((a) => a.type === 'file');
    if (files.length) um.content += '\n\n' + files.map((f) => 'File: ' + f.name + '\n```\n' + f.text + '\n```').join('\n\n');
    if (imgs.length) { um.thumbs = imgs.map((a) => a.thumb); um._full = imgs.map((a) => a.full); vision = true; }
    attach = []; renderAttach();
  }
  chat.push(um); saveChat(); msgsEl().appendChild(bubble(um)); scrollDown();
  PLUG.hooks.send.forEach((fn) => { try { fn(text); } catch (_) {} });
  try { await ask(vision); } catch (e) { setBusy(false); statusEl = null; addSys('❌ Reply ivvalekapoya: ' + (e && e.message) + '\n🩹 Auto-solve try chestanu.'); logHealth('error', 'ask: ' + (e && e.message)); try { autoFixError('ask() crashed: ' + (e && e.message)); } catch (_) {} }
}

async function ask(vision, aopt) {
  aopt = aopt || {};
  const hist = chat.filter((m) => m.role === 'user' || m.role === 'assistant').slice(-16).map((m) => {
    if (m._full && m._full.length) return { role: m.role, content: [{ type: 'text', text: m.content }].concat(m._full.map((u) => ({ type: 'image_url', image_url: { url: u } }))) };
    const rq = m.replyQ ? '[Replying to ' + (m.replyRole === 'user' ? 'my earlier message' : 'your earlier message') + ': "' + m.replyQ + '"]\n' : '';
    return { role: m.role, content: rq + m.content + (m.thumbs ? ' [photo pampanu]' : '') };
  });
  const messages = [{ role: 'system', content: systemPrompt() + langRule() }].concat(hist);
  const d = document.createElement('div'); d.className = 'msg bot cursor';
  const body = document.createElement('div'); d.appendChild(body);
  statusEl = document.createElement('div'); statusEl.className = 'meta'; d.appendChild(statusEl);
  msgsEl().appendChild(d); scrollDown();
  setBusy(true);
  curAbort = new AbortController();
  let raf = 0, latest = '';
  const onToken = (full) => {
    latest = full;
    if (raf) return;
    raf = requestAnimationFrame(() => { raf = 0; body.innerHTML = md(visibleText(latest)); scrollDown(); });
  };
  let res = null, stopped = false, partial = '', sources = [], webVia = '';
  const lastU = [...chat].reverse().find((m) => m.role === 'user');
  const qText = aopt.query || (lastU ? lastU.content : '');
  if (!vision && (aopt.forceWeb || needsWeb(qText))) {
    try {
      setStatus('🌐 Internet lo vetukutunna…');
      const q = aopt.query || await webQuery(qText, hist.slice(0, -1));
      setStatus('🌐 Search: ' + q);
      setStatus('🔎 Web + news + social media lo research chestunna…');
      const wr = await webSearch(q, aopt.news || /news|vartha|latest|today|ippudu|ee roju/i.test(qText));
      if (wr.length && (wr.src !== 'wiki' || !(S.groqKey || S.geminiKey))) { messages[0].content += webBlock(q, wr); sources = wr.slice(0, 6).map((r) => ({ title: r.title, url: r.url })); webVia = ' · 🌐 ' + new Set(wr.map((r) => r.kind)).size + ' types, ' + wr.length + ' sources'; }
      else {
        setStatus('🌐 Groq/Gemini search try chestunna…');
        let g = null;
        try { const t = await groqWebAnswer(messages); if (t) g = { text: t, provider: { name: 'Groq', model: 'gpt-oss-120b + browser search' } }; } catch (e) { logHealth('warn', e.message); }
        if (!g) { try { const gm = await geminiWebAnswer(messages); if (gm) { g = { text: gm.text, provider: { name: 'Gemini', model: 'Google Search' } }; sources = gm.sources; } } catch (e) { logHealth('warn', e.message); } }
        if (!g && wr.length) { messages[0].content += webBlock(q, wr); sources = wr.slice(0, 4).map((r) => ({ title: r.title, url: r.url })); webVia = ' · 🌐 wiki'; }
        else if (g) res = g; else messages[0].content += '\n\nNOTE: Live web search just failed. This question needs current info: say honestly you could not check the internet right now, tell the user to try again in 1 minute or use /web, and do not guess.';
      }
    } catch (e) { if (e.name === 'AbortError' && curAbort.signal.aborted) { d.remove(); setBusy(false); statusEl = null; addSys('⏹ Aapesam.'); return; } logHealth('warn', 'Web step: ' + e.message); }
  }
  try {
    if (!res) res = await callLLM(messages, onToken, curAbort.signal, vision ? { vision: true, timeoutMs: 60000 } : (webVia ? { timeoutMs: 40000 } : undefined));
  } catch (e) {
    if (e.name === 'AbortError') { stopped = true; partial = e.partial || latest; }
    else { d.remove(); setBusy(false); statusEl = null; addSys('❌ ' + e.message + '\n\nHealth 🩺 chudandi leda Settings lo keys check cheyyandi.'); return; }
  }
  if (raf) cancelAnimationFrame(raf);
  d.remove(); statusEl = null;
  const raw = res ? res.text : partial;
  const { text, images, notes, jobs } = processTags(raw || '');
  // never tell the user to search himself: if the AI dodged ("teliyadu, /web ... cheyandi"), search the web now and answer
  if (!vision && !aopt.forceWeb && !stopped && S.autoWeb !== false && /\/web\s|\/search\s|search chey|web lo (search|chud)|confirm ga teliyadu|latest (data|info)[^.]*teliyadu|i don.?t have (real.?time|current|latest)|knowledge cut/i.test(text || '')) {
    const m = String(text).match(/\/(?:web|search)\s+([^`\n.]+)/);
    setBusy(false);
    return ask(false, Object.assign({}, aopt, { forceWeb: true, query: (m ? m[1] : qText).trim() || qText }));
  }
  const srcMd = sources.length && text ? '\n\n🌐 **Sources:** ' + sources.map((r, i) => '[' + (i + 1) + '. ' + String(r.title).replace(/[\[\]]/g, '').slice(0, 50) + '](' + r.url + ')').join(' · ') : '';
  const am = { role: 'assistant', content: (text || (stopped ? '_(aapesam)_' : (notes.length ? '👇' : '…'))) + srcMd + (stopped && text ? '\n\n_(aapesam ⏹)_' : ''), images, t: now(), via: res ? res.provider.name + ' · ' + res.provider.model + webVia : 'stopped' };
  chat.push(am);
  PLUG.hooks.reply.forEach((fn) => { try { fn(text || ''); } catch (e) { logHealth('warn', 'plugin hook: ' + e.message); } });
  notes.forEach((n) => chat.push({ role: 'sys', content: n, t: now() }));
  saveChat();
  msgsEl().appendChild(bubble(am));
  notes.forEach((n) => msgsEl().appendChild(bubble({ role: 'sys', content: n })));
  scrollDown();
  setBusy(false);
  if (notes.length) { renderTodoBadge(); }
  if (S.tts && text && !stopped) speak(text);
  for (const j of (jobs || [])) { if (j.kind === 'CALENDAR') { await doCalendar(j.body); continue; } if (j.kind === 'EMAIL') { emailCard(j.body); continue; } if (j.kind === 'GOOGLE') { await doGoogle(j.body); continue; } if (j.kind === 'ROBOT') { robotRun(j.body); continue; } if (j.kind === 'FREECHECK') { await freeCheck(true); continue; } if (j.kind === 'VIDEO') await makeVideo(j.body); else if (j.kind === 'UPGRADE') { if (ghReady()) await upgrade(j.body, { retry: true }); else addSys('🔒 App ki kotha features / changes owner (Sai) matrame cheyyagalaru. Meeru owner aithe Settings ⚙️ lo GitHub token pettandi.'); } else await buildApp(j.body); }
}

/* ================= Attachments (📎 photo / code file) ================= */
let attach = [];
function setupAttach() {
  if (!document.getElementById('saiExtraCss')) {
    const st = document.createElement('style'); st.id = 'saiExtraCss';
    st.textContent = '#attBar{display:none;gap:6px;padding:6px 8px 0;background:var(--bg2);overflow-x:auto}#attBar.show{display:flex}' +
      '.att{position:relative;flex:none}.att img{height:56px;border-radius:8px;display:block}.att .fn{font-size:12px;padding:8px;border:1px solid var(--bd);border-radius:8px;max-width:140px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}' +
      '.att b{position:absolute;top:-6px;right:-6px;background:var(--bad);color:#fff;border-radius:50%;width:20px;height:20px;font-size:12px;line-height:20px;text-align:center;cursor:pointer}' +
      '.appf{width:100%;height:60dvh;border:1px solid var(--bd);border-radius:8px;background:#fff}.vid{width:100%;max-height:60dvh;border-radius:10px;background:#000;margin-top:6px}';
    document.head.appendChild(st);
  }
  const comp = $('#composer'); if (!comp || $('#att')) return;
  const b = document.createElement('button'); b.className = 'rb'; b.id = 'att'; b.title = 'Photo / file'; b.textContent = '📎';
  const fi = document.createElement('input'); fi.type = 'file'; fi.multiple = true; fi.style.display = 'none';
  fi.accept = 'image/*,.txt,.md,.js,.ts,.py,.html,.css,.json,.java,.kt,.c,.cpp,.dart,.xml,.csv,.sql,.sh';
  b.onclick = () => fi.click();
  fi.onchange = async () => { for (const f of Array.from(fi.files || [])) await addAttachment(f); fi.value = ''; };
  comp.insertBefore(b, comp.firstChild); comp.appendChild(fi);
  const bar = document.createElement('div'); bar.id = 'attBar'; comp.parentNode.insertBefore(bar, comp);
}
function resizeImg(file, max, q) {
  return new Promise((res, rej) => {
    const u = URL.createObjectURL(file); const im = new Image();
    im.onload = () => { const sc = Math.min(1, max / Math.max(im.width, im.height)); const c = document.createElement('canvas'); c.width = Math.round(im.width * sc); c.height = Math.round(im.height * sc); c.getContext('2d').drawImage(im, 0, 0, c.width, c.height); URL.revokeObjectURL(u); res(c.toDataURL('image/jpeg', q)); };
    im.onerror = () => { URL.revokeObjectURL(u); rej(new Error('Photo open avvaledu')); };
    im.src = u;
  });
}
async function addAttachment(f) {
  try {
    if (attach.length >= 4) { toast('Max 4 attachments'); return; }
    if (/^image\//.test(f.type)) {
      attach.push({ type: 'img', name: f.name, full: await resizeImg(f, 1024, 0.82), thumb: await resizeImg(f, 220, 0.6) });
    } else {
      if (f.size > 120000) { toast('File chala pedda (max 120 KB)'); return; }
      attach.push({ type: 'file', name: f.name, text: await f.text() });
    }
    renderAttach();
  } catch (e) { toast('❌ ' + e.message); }
}
function renderAttach() {
  const bar = $('#attBar'); if (!bar) return;
  bar.innerHTML = attach.map((a, i) => '<div class="att">' + (a.type === 'img' ? '<img src="' + a.thumb + '">' : '<div class="fn">📄 ' + esc(a.name) + '</div>') + '<b data-i="' + i + '">✕</b></div>').join('');
  bar.classList.toggle('show', attach.length > 0);
  bar.querySelectorAll('b').forEach((x) => (x.onclick = () => { attach.splice(+x.dataset.i, 1); renderAttach(); }));
}

/* ================= /video : AI images -> slideshow video (canvas + MediaRecorder, 100% free) ================= */
function loadImage(url) {
  return new Promise((res, rej) => {
    const im = new Image(); im.crossOrigin = 'anonymous';
    const t = setTimeout(() => rej(new Error('image timeout')), 90000);
    im.onload = () => { clearTimeout(t); res(im); }; im.onerror = () => { clearTimeout(t); rej(new Error('image load fail')); };
    im.src = url;
  });
}
function wrapLines(ctx, text, maxW) {
  const words = String(text).split(/\s+/); const lines = []; let line = '';
  words.forEach((w) => { const t = line ? line + ' ' + w : w; if (ctx.measureText(t).width > maxW && line) { lines.push(line); line = w; } else line = t; });
  if (line) lines.push(line); return lines.slice(0, 3);
}
/* one scene picture: Pollinations -> Pollinations turbo -> HF FLUX -> Puter -> (wait for the free slot) -> own drawn card. Never empty. */
async function sceneImage(sc, u, i, W, H, rep) {
  const tries = [
    ['Pollinations', () => loadImage(u)],
    ['Pollinations turbo', () => loadImage(u.replace('&seed=', '&model=turbo&seed='))],
    ['HF FLUX', async () => (S.useHF !== false ? loadImage(await hfImage(sc.prompt + ', vertical')) : null)],
    ['Puter', async () => (puterOk() ? loadImage(await puterImage(sc.prompt).catch(puterFail)) : null)],
    ['Pollinations (46s wait)', async () => { await sleep(46000); return loadImage(u.replace('&seed=', '&seed=1')); }]
  ];
  for (let k = 0; k < tries.length; k++) {
    if (curAbort && curAbort.signal.aborted) throw Object.assign(new Error('Stopped'), { name: 'AbortError' });
    if (k === 4 && i > 1) break;                         // long wait only for the first scenes
    try { const im = await tries[k][1](); if (im) { if (k) rep.push([true, 'Scene ' + (i + 1) + ': ' + tries[k][0]]); return im; } }
    catch (e) { if (e && e.name === 'AbortError') throw e; logHealth('warn', 'Video image ' + (i + 1) + ' ' + tries[k][0] + ': ' + ((e && e.message) || e)); }
  }
  rep.push([false, 'Scene ' + (i + 1) + ': free images busy – own colour card vaadanu']);
  const c = document.createElement('canvas'); c.width = W; c.height = H; const x = c.getContext('2d');
  const g = x.createLinearGradient(0, 0, W, H); g.addColorStop(0, 'hsl(' + ((i * 67) % 360) + ',55%,25%)'); g.addColorStop(1, 'hsl(' + ((i * 67 + 140) % 360) + ',60%,45%)');
  x.fillStyle = g; x.fillRect(0, 0, W, H); x.fillStyle = '#fff'; x.font = 'bold 52px sans-serif'; x.textAlign = 'center';
  wrapLines(x, sc.caption || sc.prompt.slice(0, 60), W - 100).forEach((l, n) => x.fillText(l, W / 2, H / 2 - 60 + n * 64));
  return loadImage(c.toDataURL('image/jpeg', 0.9));
}
async function makeSlideshow(idea) {
  if (busy) { toast('Konchem wait – inka pani avthondi'); return; }
  if (!window.MediaRecorder || !HTMLCanvasElement.prototype.captureStream) { addSys('❌ Ee browser lo video recording support ledu. Chrome lo open cheyyandi.'); return; }
  setBusy(true); curAbort = new AbortController();
  const card = document.createElement('div'); card.className = 'msg bot'; card.innerHTML = '<b>🎬 Video: ' + esc(idea) + '</b>';
  statusEl = document.createElement('div'); statusEl.className = 'meta'; card.appendChild(statusEl);
  msgsEl().appendChild(card); scrollDown();
  try {
    setStatus('✍️ Scenes raastunna…');
    let scenes = null;
    try {
      const r = await callLLM([{ role: 'system', content: 'You plan short vertical videos. Reply ONLY with JSON: {"title":"...","scenes":[{"prompt":"detailed English image prompt, cinematic, vertical","caption":"short caption in the user\'s language/style (Tenglish ok), max 8 words"}]} with 5 or 6 scenes that tell the story in order. Same characters/style across scenes.' }, { role: 'user', content: idea }], null, curAbort.signal, { temperature: 0.8 });
      const j = JSON.parse((r.text.match(/\{[\s\S]*\}/) || ['{}'])[0]);
      scenes = (j.scenes || []).filter((x) => x && x.prompt).slice(0, 6);
    } catch (e) { if (e.name === 'AbortError') throw e; }
    if (!scenes || scenes.length < 2) scenes = [1, 2, 3, 4].map((i) => ({ prompt: idea + ', cinematic scene ' + i + ' of 4, vertical', caption: '' }));
    const W = 720, H = 1280, seed = Math.floor(Math.random() * 1e6);
    const imgs = [], vrep = [];
    for (let i = 0; i < scenes.length; i++) {
      setStatus('🎨 Image ' + (i + 1) + '/' + scenes.length + ' create avthondi…');
      const u = 'https://image.pollinations.ai/prompt/' + encodeURIComponent(scenes[i].prompt.slice(0, 500)) + '?width=' + W + '&height=' + Math.round(H / WM_KEEP) + '&nologo=true&seed=' + (seed + i);
      const im = await sceneImage(scenes[i], u, i, W, H, vrep);
      imgs.push({ im, cap: scenes[i].caption || '' });
      if (curAbort.signal.aborted) throw Object.assign(new Error('Stopped'), { name: 'AbortError' });
    }
    if (imgs.length < 2) throw new Error('Images load avvaledu (internet slow?). Malli try cheyyandi.');
    setStatus('🎞️ Video render avthondi… (screen open lo unchandi)');
    const c = document.createElement('canvas'); c.width = W; c.height = H; const ctx = c.getContext('2d');
    const stream = c.captureStream(30);
    const mime = ['video/webm;codecs=vp9', 'video/webm;codecs=vp8', 'video/webm', 'video/mp4'].find((m) => MediaRecorder.isTypeSupported(m)) || '';
    const rec = new MediaRecorder(stream, mime ? { mimeType: mime, videoBitsPerSecond: 3000000 } : undefined);
    const chunks = []; rec.ondataavailable = (e) => { if (e.data && e.data.size) chunks.push(e.data); };
    const done = new Promise((r) => (rec.onstop = r));
    const PER = 3200, FADE = 600, total = imgs.length * PER;
    const draw = (t) => {
      const i = Math.min(imgs.length - 1, Math.floor(t / PER)), lt = t - i * PER;
      const paint = (k, local, alpha) => {
        const { im, cap } = imgs[k]; const z = 1.0 + 0.12 * (local / PER), dir = k % 2 ? -1 : 1;
        const sw = W * z, sh = H * z; ctx.globalAlpha = alpha;
        ctx.drawImage(im, 0, 0, im.width, Math.round(im.height * WM_KEEP), (W - sw) / 2 + dir * 20 * (local / PER), (H - sh) / 2, sw, sh);
        if (cap) {
          ctx.font = 'bold 44px sans-serif'; ctx.textAlign = 'center';
          const ls = wrapLines(ctx, cap, W - 80); const y0 = H - 140 - (ls.length - 1) * 54;
          ctx.fillStyle = 'rgba(0,0,0,0.45)'; ctx.fillRect(0, y0 - 60, W, ls.length * 54 + 50);
          ctx.fillStyle = '#fff'; ls.forEach((l, n) => ctx.fillText(l, W / 2, y0 + n * 54));
        }
        ctx.globalAlpha = 1;
      };
      ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, H);
      paint(i, lt, 1);
      if (lt > PER - FADE && i + 1 < imgs.length) paint(i + 1, lt - PER, (lt - (PER - FADE)) / FADE);
    };
    draw(0); rec.start(250);
    const t0 = performance.now();
    await new Promise((resolve) => {
      const tick = () => { const t = performance.now() - t0; if (t >= total || curAbort.signal.aborted) return resolve(); draw(t); setStatus('🎞️ Render ' + Math.round((t / total) * 100) + '%'); requestAnimationFrame(tick); };
      requestAnimationFrame(tick);
    });
    rec.stop(); await done;
    if (curAbort.signal.aborted) throw Object.assign(new Error('Stopped'), { name: 'AbortError' });
    const blob = new Blob(chunks, { type: (mime || 'video/webm').split(';')[0] });
    const url = URL.createObjectURL(blob);
    const ext = /mp4/.test(mime) ? 'mp4' : 'webm';
    statusEl.remove(); statusEl = null;
    const v = document.createElement('video'); v.className = 'vid'; v.src = url; v.controls = true; v.playsInline = true; card.appendChild(v);
    const a = document.createElement('a'); a.href = url; a.download = 'sai-video-' + Date.now() + '.' + ext; a.className = 'btn pri'; a.style.display = 'inline-block'; a.style.marginTop = '6px'; a.textContent = '⬇️ Download video'; card.appendChild(a);
    const mt = document.createElement('div'); mt.className = 'meta'; mt.textContent = imgs.length + ' scenes · ' + Math.round(total / 1000) + 's · ' + Math.round(blob.size / 1024) + ' KB · chat lo save avvadu, download cheskondi'; card.appendChild(mt);
    chat.push({ role: 'assistant', content: '🎬 Video chesa: ' + idea + ' (' + imgs.length + ' scenes). Malli kavalante `/video ' + idea + '`', t: now(), via: 'Sai video maker' }); saveChat();
    if (vrep.length) report('Video – free backups vaadanu', vrep);
    scrollDown();
  } catch (e) {
    card.remove(); addSys(e.name === 'AbortError' ? '⏹ Video aapesam' : '❌ Video fail: ' + e.message);
  } finally { statusEl = null; setBusy(false); }
}

/* ================= Photo edit / VFX: HF Qwen-Edit -> HF FLUX Kontext -> Puter -> local canvas VFX (unlimited) ================= */
const EDIT_RE = /\b(edit|change|make|add|remove|replace|vfx|effect|effects|background|bg|style|convert|turn|cartoon|anime|ghibli|marchu|maarchu|cheyyi|chey|cheyyu|pettu|teeseyi|teesey|glow|neon|fire|rain|snow|cinematic|vintage|sketch|poster)\b/i;
async function gradioCall(space, ep, data, maxMs) {
  const base = 'https://' + space.toLowerCase().replace(/[\/._]/g, '-') + '.hf.space/gradio_api';
  const au = S.hfToken ? { Authorization: 'Bearer ' + hfTok() } : {};
  const r = await fetch(base + '/call/' + ep, { method: 'POST', headers: Object.assign({ 'Content-Type': 'application/json' }, au), body: JSON.stringify({ data }) });
  if (!r.ok) throw new Error(space + ' ' + r.status);
  const { event_id } = await r.json();
  const ctl = new AbortController(); const to = setTimeout(() => ctl.abort(), maxMs || 240000);
  try {
    const txt = await (await fetch(base + '/call/' + ep + '/' + event_id, { headers: au, signal: ctl.signal })).text();
    const ev = [...txt.matchAll(/event: (\w+)\ndata: (.*)/g)]; const last = ev[ev.length - 1];
    if (!last || last[1] !== 'complete') { const m = (last && last[2]) || ''; throw new Error(/quota|limit/i.test(m) ? 'quota' : (space + ': ' + m.slice(0, 90))); }
    const d = JSON.parse(last[2]); const f = d[0] && (d[0].image || d[0].video || d[0]);
    return (f && (f.url || (f.path ? base + '/file=' + f.path : ''))) || '';
  } finally { clearTimeout(to); }
}
async function puterEdit(prompt, dataUrl) {
  const p = await puterReady(); if (!p) return null;
  const m = /^data:([^;]+);base64,(.*)$/.exec(dataUrl); if (!m) return null;
  const el = await p.ai.txt2img(prompt, { model: 'gemini-2.5-flash-image-preview', input_image: m[2], input_image_mime_type: m[1] });
  return el && (el.src || String(el));
}
/* local VFX: always free, unlimited, works offline */
async function localVfx(dataUrl, instr) {
  const t = instr.toLowerCase(); const im = await loadImage(dataUrl);
  const c = document.createElement('canvas'); c.width = im.naturalWidth || im.width; c.height = im.naturalHeight || im.height;
  const x = c.getContext('2d'); const W = c.width, H = c.height; const has = (re) => re.test(t);
  let f = '';
  if (has(/b&w|black and white|black & white|bw|grey|gray/)) f += 'grayscale(1) contrast(1.2) ';
  if (has(/vintage|old|retro|sepia/)) f += 'sepia(0.7) contrast(1.1) saturate(0.8) ';
  if (has(/night|dark|neon|cyber/)) f += 'brightness(0.65) contrast(1.25) saturate(1.4) hue-rotate(-15deg) ';
  if (has(/cinematic|movie|film/)) f += 'contrast(1.15) saturate(1.15) ';
  if (has(/bright|light/)) f += 'brightness(1.2) ';
  if (has(/sketch|pencil/)) f += 'grayscale(1) contrast(2.2) brightness(1.3) ';
  if (has(/cartoon|anime|poster/)) f += 'saturate(1.9) contrast(1.4) ';
  x.filter = f.trim() || 'contrast(1.1) saturate(1.2)'; x.drawImage(im, 0, 0, W, H); x.filter = 'none';
  const ov = (col, op) => { x.globalAlpha = op; x.fillStyle = col; x.fillRect(0, 0, W, H); x.globalAlpha = 1; };
  if (has(/cinematic|movie|film/)) { x.globalCompositeOperation = 'soft-light'; ov('#0b6d78', 0.35); x.globalCompositeOperation = 'overlay'; ov('#ff8a3d', 0.18); x.globalCompositeOperation = 'source-over'; x.fillStyle = '#000'; x.fillRect(0, 0, W, H * 0.1); x.fillRect(0, H * 0.9, W, H * 0.1); }
  if (has(/neon|cyber/)) { x.globalCompositeOperation = 'screen'; const g = x.createLinearGradient(0, 0, W, H); g.addColorStop(0, 'rgba(255,0,200,.35)'); g.addColorStop(1, 'rgba(0,220,255,.35)'); x.fillStyle = g; x.fillRect(0, 0, W, H); x.globalCompositeOperation = 'source-over'; }
  if (has(/glow|bloom|dream|magic/)) { x.globalCompositeOperation = 'screen'; x.filter = 'blur(' + Math.round(W / 60) + 'px) brightness(1.1)'; x.globalAlpha = 0.55; x.drawImage(c, 0, 0); x.filter = 'none'; x.globalAlpha = 1; x.globalCompositeOperation = 'source-over'; }
  if (has(/fire|flame|explosion|blast|agni/)) { const g = x.createLinearGradient(0, H, 0, H * 0.35); g.addColorStop(0, 'rgba(255,80,0,.75)'); g.addColorStop(1, 'rgba(255,160,0,0)'); x.globalCompositeOperation = 'screen'; x.fillStyle = g; x.fillRect(0, 0, W, H); for (let i = 0; i < 160; i++) { x.fillStyle = 'rgba(255,' + (120 + Math.random() * 120 | 0) + ',0,' + Math.random().toFixed(2) + ')'; x.beginPath(); x.arc(Math.random() * W, H * 0.4 + Math.random() * H * 0.6, 1 + Math.random() * W / 250, 0, 7); x.fill(); } x.globalCompositeOperation = 'source-over'; }
  if (has(/rain|varsham/)) { ov('#1d2b3a', 0.25); x.strokeStyle = 'rgba(220,230,255,.45)'; x.lineWidth = Math.max(1, W / 700); for (let i = 0; i < 700; i++) { const a = Math.random() * W, b = Math.random() * H, l = H / 25 + Math.random() * H / 25; x.beginPath(); x.moveTo(a, b); x.lineTo(a - l * 0.25, b + l); x.stroke(); } }
  if (has(/snow|manchu/)) { for (let i = 0; i < 500; i++) { x.fillStyle = 'rgba(255,255,255,' + (0.5 + Math.random() * 0.5).toFixed(2) + ')'; x.beginPath(); x.arc(Math.random() * W, Math.random() * H, 1 + Math.random() * W / 300, 0, 7); x.fill(); } }
  if (has(/light ?leak|sun ?ray|god ?ray|lens flare/)) { const g = x.createRadialGradient(W * 0.85, H * 0.1, 0, W * 0.85, H * 0.1, W * 0.8); g.addColorStop(0, 'rgba(255,240,200,.85)'); g.addColorStop(1, 'rgba(255,200,120,0)'); x.globalCompositeOperation = 'screen'; x.fillStyle = g; x.fillRect(0, 0, W, H); x.globalCompositeOperation = 'source-over'; }
  if (has(/vintage|old|retro|grain|film/)) { for (let i = 0; i < W * H / 60; i++) { x.fillStyle = 'rgba(' + (Math.random() < 0.5 ? '0,0,0' : '255,255,255') + ',.08)'; x.fillRect(Math.random() * W, Math.random() * H, 1.5, 1.5); } }
  const v = x.createRadialGradient(W / 2, H / 2, Math.min(W, H) * 0.35, W / 2, H / 2, Math.max(W, H) * 0.75); v.addColorStop(0, 'rgba(0,0,0,0)'); v.addColorStop(1, 'rgba(0,0,0,.45)'); x.fillStyle = v; x.fillRect(0, 0, W, H);
  const tm = /(?:text|title|rayi|raayi|rasi)\s*[:=]\s*["']?([^"'\n]{1,60})/i.exec(instr);
  if (tm) { const fs = Math.round(W / 11); x.font = '900 ' + fs + 'px system-ui, sans-serif'; x.textAlign = 'center'; x.lineWidth = fs / 7; x.strokeStyle = 'rgba(0,0,0,.85)'; x.fillStyle = '#fff'; x.shadowColor = 'rgba(255,170,0,.9)'; x.shadowBlur = fs / 2; x.strokeText(tm[1], W / 2, H * 0.86); x.fillText(tm[1], W / 2, H * 0.86); x.shadowBlur = 0; }
  return c.toDataURL('image/jpeg', 0.9);
}
async function editImage(instr, dataUrl) {
  if (busy) { toast('Konchem wait – inka pani avthondi'); return; }
  setBusy(true);
  const card = document.createElement('div'); card.className = 'msg bot'; card.innerHTML = '<b>🪄 Photo edit: ' + esc(instr) + '</b>';
  statusEl = document.createElement('div'); statusEl.className = 'meta'; card.appendChild(statusEl); msgsEl().appendChild(card); scrollDown();
  const t0 = now(); let stage = 'AI edit'; const tick = setInterval(() => setStatus('🪄 ' + stage + '… ' + Math.round((now() - t0) / 1000) + 's (app open lo unchandi)'), 1000);
  const pr = await exactPrompt(instr);
  const img = { url: dataUrl, meta: { _type: 'gradio.FileData' } };
  const tries = [
    ['HF Qwen Image Edit', () => (S.useHF !== false ? gradioCall('multimodalart/Qwen-Image-Edit-Fast', 'infer', [img, pr, 0, true, 1, 8, true]) : null)],
    ['HF FLUX Kontext', () => (S.useHF !== false ? gradioCall('black-forest-labs/FLUX.1-Kontext-Dev', 'infer', [img, pr, 0, true, 2.5, 28]) : null)],
    ['Puter', () => (puterOk() ? puterEdit(pr, dataUrl).catch(puterFail) : null)],
    ['Local VFX (unlimited)', () => localVfx(dataUrl, instr)]
  ];
  let out = '', via = '';
  for (const [name, fn] of tries) {
    stage = name;
    try { out = await fn(); if (out) { via = name; break; } } catch (e) { logHealth('warn', 'edit ' + name + ': ' + ((e && e.message) || e)); }
  }
  clearInterval(tick); statusEl.remove(); statusEl = null; setBusy(false);
  if (!out) { card.innerHTML += '<div class="meta">❌ Edit avvaledu – malli try cheyyandi.</div>'; return; }
  lastEditOut = out;
  addImg(card, out);
  const meta = document.createElement('div'); meta.className = 'meta'; meta.textContent = '✨ ' + via + (via.startsWith('Local') ? ' – AI busy/limit, free effects vaadanu' : ''); card.appendChild(meta);
  const again = document.createElement('button'); again.className = 'btn'; again.textContent = '✏️ Deenne malli edit'; again.style.marginTop = '6px';
  again.onclick = async () => { try { const im = await loadImage(out); const c = document.createElement('canvas'); const k = Math.min(1, 1024 / Math.max(im.width, im.height)); c.width = im.width * k; c.height = im.height * k; c.getContext('2d').drawImage(im, 0, 0, c.width, c.height); const d = c.toDataURL('image/jpeg', 0.85); attach = [{ type: 'img', name: 'edit.jpg', full: d, thumb: d }]; renderAttach(); $('#inp').focus(); toast('Photo attach ayyindi – inka em cheyyalo rayandi'); } catch (e) { toast('❌ ' + e.message); } };
  card.appendChild(again);
  chat.push({ role: 'assistant', content: '🪄 ' + instr, images: [out.startsWith('data:') ? '' : out].filter(Boolean), t: now(), via }); saveChat(); scrollDown();
}

/* ================= Hugging Face free daily GPU (Wan 2.2 image-to-video) ================= */
function hfTok() { return String(S.hfToken || '').replace(/[^\x21-\x7e]/g, ''); }
const HF_SPACE_DEF = 'zerogpu-aoti/wan2-2-fp8da-aoti-faster';
function hfBase() { const sp = (S.hfSpace || HF_SPACE_DEF).trim(); return 'https://' + sp.toLowerCase().replace(/[\/._]/g, '-') + '.hf.space/gradio_api'; }
async function hfVideo(idea, img) {
  const base = hfBase();
  const imgUrl = img || ('https://image.pollinations.ai/prompt/' + encodeURIComponent(idea + ', cinematic, vertical, high detail') + '?width=480&height=' + Math.round(832 / WM_KEEP) + '&nologo=true&seed=' + Math.floor(Math.random() * 1e6));
  const h = { 'Content-Type': 'application/json' }; if (S.hfToken) h.Authorization = 'Bearer ' + hfTok();
  const body = { data: [{ url: imgUrl, meta: { _type: 'gradio.FileData' } }, idea + ', smooth natural motion, cinematic', 6, '', 3.5, 1, 1, 42, true] };
  const r = await fetch(base + '/call/generate_video', { method: 'POST', headers: h, body: JSON.stringify(body) });
  if (!r.ok) throw new Error('HF ' + r.status);
  const { event_id } = await r.json();
  const ctl = new AbortController(); const to = setTimeout(() => ctl.abort(), 300000);
  try {
    const sr = await fetch(base + '/call/generate_video/' + event_id, { headers: S.hfToken ? { Authorization: 'Bearer ' + hfTok() } : {}, signal: ctl.signal });
    const txt = await sr.text();
    const ev = [...txt.matchAll(/event: (\w+)\ndata: (.*)/g)];
    const last = ev[ev.length - 1];
    if (!last || last[1] !== 'complete') { const m = (last && last[2]) || ''; throw new Error(/quota|limit/i.test(m) ? 'quota' : 'HF video error ' + m.slice(0, 100)); }
    const d = JSON.parse(last[2]); const v = d[0] && (d[0].video || d[0]);
    const url = v && (v.url || (v.path ? base.replace('/gradio_api', '') + '/gradio_api/file=' + v.path : ''));
    if (!url) throw new Error('HF video url ledu');
    return url;
  } finally { clearTimeout(to); }
}
async function makeVideosMany(n, idea) {
  n = Math.max(1, Math.min(5, n | 0));
  const angles = ['wide shot', 'close-up', 'aerial drone view', 'slow pan', 'golden hour light'];
  for (let i = 0; i < n; i++) { addSys('🎬 Video ' + (i + 1) + '/' + n); await makeVideo(idea + (n > 1 ? ', ' + angles[i % angles.length] : '')); }
  addSys('✅ ' + n + ' videos ready.');
}

/* ================= Puter (free account, no API key): AI video, AI chat backup, free app hosting ================= */
let puterLoading = null;
function loadPuter() {
  if (window.puter && window.puter.ai) return Promise.resolve(window.puter);
  if (puterLoading) return puterLoading;
  puterLoading = new Promise((res, rej) => {
    const s = document.createElement('script'); s.src = 'https://js.puter.com/v2/'; s.async = true;
    const t = setTimeout(() => { puterLoading = null; rej(new Error('Puter load timeout')); }, 25000);
    s.onload = () => { const w = () => (window.puter && window.puter.ai ? (clearTimeout(t), res(window.puter)) : setTimeout(w, 100)); w(); };
    s.onerror = () => { clearTimeout(t); puterLoading = null; rej(new Error('Puter load avvaledu (internet?)')); };
    document.head.appendChild(s);
  });
  return puterLoading;
}
async function puterReady() {
  if (!S.usePuter) return null;
  try { const p = await loadPuter(); return (p.auth && p.auth.isSignedIn()) ? p : null; } catch (e) { logHealth('warn', e.message); return null; }
}
async function puterSignIn() {
  const p = await loadPuter();
  await p.auth.signIn();
  let u = ''; try { u = (await p.auth.getUser()).username; } catch (_) {}
  S.usePuter = true; S.puterUser = u || 'connected'; saveSettings();
  return u;
}
/* ================= Cloud login + auto chat save (Puter free account) ================= */
const CLOUD_FILE = 'sai_agent_cloud.json';
let cloudTimer = null, cloudBusy = false;
function cloudBtn(state) { const b = document.getElementById('bCloud'); if (!b) return; b.textContent = S.puterUser ? (state || '☁️') : '👤'; b.title = S.puterUser ? 'Login: ' + S.puterUser + ' (chats auto save)' : 'Login – chats cloud lo auto save'; }
function cloudSaveSoon() { if (PREVIEW || LKG_MODE || !S.puterUser || S.cloudSync === false) return; clearTimeout(cloudTimer); cloudTimer = setTimeout(() => { cloudSave(); }, 4000); }
async function cloudSave() {
  if (cloudBusy) { cloudSaveSoon(); return false; }
  const p = await puterReady(); if (!p) return false;
  cloudBusy = true; cloudBtn('⏳');
  try {
    const t = parseInt(localStorage.getItem('sai_local_t') || String(now()), 10);
    { const c = convs.find((x) => x.id === curConv); if (c) c.msgs = cleanChat(); }
    const data = { v: 2, t, user: S.puterUser, convs, deleted: deletedConvs.slice(-300), memory, todos, settings: S };
    await p.fs.write(CLOUD_FILE, JSON.stringify(data), { overwrite: true, createMissingParents: true });
    localStorage.setItem('sai_cloud_t', String(t)); cloudBtn('☁️'); return true;
  } catch (e) { logHealth('warn', 'Cloud save fail: ' + (e && (e.message || e.code) || e)); cloudBtn('⚠️'); return false; }
  finally { cloudBusy = false; }
}
async function cloudRead(p) {
  try { const b = await p.fs.read(CLOUD_FILE); const txt = typeof b === 'string' ? b : await b.text(); const d = JSON.parse(txt); if (d && !Array.isArray(d.convs) && Array.isArray(d.chat)) d.convs = [{ id: 'c' + (d.t || 1), title: convTitle(d.chat), t: d.t || 1, pin: false, msgs: d.chat }]; return d && Array.isArray(d.convs) ? d : null; }
  catch (e) { const m = String(e && (e.message || e.code) || e); if (!/exist|not.?found|404/i.test(m)) logHealth('warn', 'Cloud read fail: ' + m); return null; }
}
async function cloudSync(showMsg) {
  const p = await puterReady(); if (!p) { if (showMsg) addSys('👤 Login avvaledu. Top lo 👤 tap cheyyandi leda `/login`.'); return; }
  const d = await cloudRead(p);
  const localT = parseInt(localStorage.getItem('sai_local_t') || '0', 10);
  if (d) {
    // merge every chat by id: the newer copy of each chat wins, nothing is lost
    const del = new Set(deletedConvs.concat(d.deleted || []));
    deletedConvs = Array.from(del).slice(-300); store.set('sai_conv_del', deletedConvs);
    const map = {}; convs.forEach((c) => { map[c.id] = c; });
    let changed = 0;
    (d.convs || []).forEach((c) => { if (!c || !c.id || !Array.isArray(c.msgs)) return; if (!map[c.id] || (c.t || 0) > (map[c.id].t || 0)) { map[c.id] = c; changed++; } });
    convs = Object.values(map).filter((c) => !del.has(c.id));
    if (!convs.length) convs = [{ id: 'c' + now(), title: 'Kotha chat', t: now(), pin: false, msgs: [] }];
    if (!convs.some((c) => c.id === curConv)) curConv = convs.slice().sort((a, b) => b.t - a.t)[0].id;
    chat = convs.find((c) => c.id === curConv).msgs;
    if (d.t > localT) { memory = Array.isArray(d.memory) ? d.memory : memory; todos = Array.isArray(d.todos) ? d.todos : todos;
    if (d.settings && typeof d.settings === 'object') for (const k of ['groqKey', 'geminiKey', 'orKey', 'hfToken', 'ghToken', 'gClientId', 'xUrl', 'xKey', 'xModel']) if (!S[k] && d.settings[k]) S[k] = d.settings[k];
    }
    validateState(); { const c = convs.find((x) => x.id === curConv); if (c) c.msgs = chat; }
    saveConvs(); store.set(K.mem, memory); store.set(K.todos, todos); saveSettings();
    if (d.t > localT) localStorage.setItem('sai_local_t', String(d.t));
    renderAll(); cloudBtn('☁️');
    if (changed && showMsg !== false) toast('☁️ Cloud nundi ' + changed + ' chats sync ayyayi', 3000);
    const ok = await cloudSave();
    if (showMsg) addSys(ok ? '☁️ Mee ' + convs.length + ' chats cloud lo safe.' : '⚠️ Cloud save avvaledu, `/health` chudandi. Phone lo chats safe ga unnayi.');
  } else {
    const ok = await cloudSave();
    if (showMsg) addSys(ok ? '☁️ Mee ' + convs.length + ' chats cloud lo save ayyayi.' : '⚠️ Cloud save avvaledu, `/health` chudandi. Phone lo chats safe ga unnayi.');
  }
}
async function cloudLogin() {
  if (S.puterUser) { await cloudSync(true); return; }
  try {
    const u = await puterSignIn(); S.cloudSync = true; saveSettings(); cloudBtn();
    addSys('✅ Login ayyindi: **' + esc(u || S.puterUser) + '**. Ippati nundi chats auto ga cloud lo save. Next time app open chesthe auto login.');
    await cloudSync(false);
  } catch (e) { addSys('⚠️ Login avvaledu: ' + esc(e && (e.message || e.code) || 'cancel') + '. Malli 👤 tap cheyyandi.'); }
}
async function cloudLogout() {
  if (!confirm('Logout cheyyala? Mee chats cloud lo safe ga untayi; ee phone nundi teesestham (vere vallu chudakunda).')) return;
  try { await cloudSave(); } catch (_) {}
  try { const p = await loadPuter(); p.auth.signOut(); } catch (_) {}
  S.puterUser = ''; S.cloudSync = false; saveSettings();
  convs = [{ id: 'c' + now(), title: 'Kotha chat', t: now(), pin: false, msgs: [] }]; curConv = convs[0].id; chat = convs[0].msgs; memory = []; todos = [];
  saveConvs(); store.set(K.mem, memory); store.set(K.todos, todos); localStorage.removeItem('sai_local_t');
  renderAll(); cloudBtn(); closeDrawer(); addSys('👋 Logout ayyindi. Malli login aithe mee chats anni tirigi vastayi.');
}
function cloudBoot() {
  const h = document.querySelector('header'), set = document.getElementById('bSet');
  if (h && !document.getElementById('bCloud')) { const b = document.createElement('button'); b.className = 'ib'; b.id = 'bCloud'; b.onclick = () => { if (S.puterUser) { toast('☁️ ' + S.puterUser + ' – sync avthondi… (logout: /logout)', 2500); cloudSync(true); } else cloudLogin(); }; h.insertBefore(b, set || null); }
  cloudBtn();
  if (PREVIEW || LKG_MODE) return;
  if (S.puterUser) {
    // auto login: Puter keeps the session; just check and sync
    loadPuter().then((p) => { if (p.auth.isSignedIn()) { cloudSync(false); } else { S.puterUser = ''; saveSettings(); cloudBtn(); addSys('👤 Login expire ayyindi. 👤 tap chesi malli login avvandi – chats cloud nundi vastayi.'); } }).catch((e) => logHealth('warn', 'Puter load: ' + e.message));
  } else if (!S.cloudAsked && S.setupDone) {
    S.cloudAsked = true; saveSettings();
    setTimeout(() => addSys('👤 **Login** cheste chats auto ga cloud lo save, phone marchina vastayi. Free (Puter account). Top lo 👤 tap cheyyandi leda `/login`.'), 2500);
  }
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden' && S.puterUser && S.cloudSync !== false) { clearTimeout(cloudTimer); cloudSave(); } });
}

/* ================= Owner: test (dev) mode + Publish to all users ================= */
function isOwner() { return !!(S.ghToken && S.ghOwner && S.ghRepo); }
function isDev() { return isOwner() && localStorage.getItem('sai_dev') !== '0'; }
function cmpV(a, b) { const x = String(a || '0').split('.').map((n) => parseInt(n, 10) || 0), y = String(b || '0').split('.').map((n) => parseInt(n, 10) || 0); for (let i = 0; i < 3; i++) { if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) - (y[i] || 0); } return 0; }
function syncDevFlag() { try { if (isDev()) localStorage.setItem('sai_dev', '1'); else if (!isOwner()) localStorage.removeItem('sai_dev'); } catch (_) {} }
async function devStatus() {
  const out = { live: '', dev: '', coreNew: false, plugNew: false };
  try { out.live = JSON.parse((await ghGetFile('version.json')).text).version; } catch (_) {}
  try { out.dev = JSON.parse((await ghGetFile('dev.json')).text).version; out.coreNew = cmpV(out.dev, out.live) > 0; } catch (_) {}
  try { const a = (await ghGetFile('plugins-dev.json')).text, b = (await ghGetFile('plugins.json').catch(() => ({ text: '[]' }))).text; out.plugNew = a.trim() !== b.trim(); } catch (_) {}
  return out;
}
async function publishAll() {
  if (!isOwner()) { addSys('🔒 Publish owner (Sai) matrame cheyyagalaru.'); return; }
  if (busy) return;
  setBusy(true);
  try {
    addSys('🚀 Test lo unna changes check chestunna…');
    const st = await devStatus();
    if (!st.coreNew && !st.plugNew) { addSys('✅ Publish cheyyadaniki kotha changes levu. Andaru already latest (v' + (st.live || '?') + ') lo unnaru.'); return; }
    const bad = Object.keys(store.get('sai_plugin_bad', {}));
    if (bad.length && !confirm('Konni features lo errors unnayi (' + bad.join(', ') + '). Ayina publish cheyyala?')) { addSys('⏸️ Publish aapesam. Errors fix ayyaka malli try cheyyandi.'); return; }
    if (st.coreNew) {
      const dev = await ghGetFile('app-dev.js');
      try { new Function(dev.text); } catch (e) { throw new Error('Test version lo syntax error – publish cheyyanu: ' + e.message); }
      if (!(await bootTest(dev.text))) throw new Error('Test version boot avvaledu – publish cheyyanu');
      const live = await ghGetFile('app.js'); const vf = await ghGetFile('version.json');
      await ghPutFile('app.js', dev.text, live.sha, 'Publish v' + st.dev + ' to all users');
      await ghPutFile('version.json', JSON.stringify({ version: st.dev }, null, 2) + '\n', vf.sha, 'Publish v' + st.dev);
    }
    if (st.plugNew) {
      const pd = await ghGetFile('plugins-dev.json'); let pl = null; try { pl = await ghGetFile('plugins.json'); } catch (_) {}
      await ghPutFile('plugins.json', pd.text, pl && pl.sha, 'Publish features to all users');
    }
    addSys('🚀 **Publish ayyindi!** ' + (st.coreNew ? 'App v' + st.dev + ' ' : '') + (st.plugNew ? '+ kotha features ' : '') + 'andariki 1-2 min lo auto update avtundi.');
  } catch (e) { addSys('❌ Publish fail: ' + e.message + '\nLive version maaraledu (safe).'); logHealth('warn', 'publish: ' + e.message); }
  finally { setBusy(false); }
}

/* ================= Side bar (chats list, search, profile) ================= */
function newChat() {
  const cur = convs.find((c) => c.id === curConv);
  if (cur && !cur.msgs.length) { closeDrawer(); renderChat(); return; }
  const c = { id: 'c' + now(), title: 'Kotha chat', t: now(), pin: false, msgs: [] };
  convs.push(c); curConv = c.id; chat = c.msgs; saveConvs(); renderChat(); closeDrawer();
  try { $('#inp').focus(); } catch (_) {}
}
function openConv(id) {
  const c = convs.find((x) => x.id === id); if (!c || busy) return;
  { const cur = convs.find((x) => x.id === curConv); if (cur) cur.msgs = cleanChat(); }
  curConv = id; chat = c.msgs; store.set('sai_cur', curConv); renderChat(); closeDrawer();
}
function convMenu(id) {
  const c = convs.find((x) => x.id === id); if (!c) return;
  openSheet(head('💬 ' + esc(c.title)) +
    '<button class="btn" id="cmPin">' + (c.pin ? '📌 Unpin' : '📌 Pin') + '</button><button class="btn" id="cmRen">✏️ Rename</button><button class="btn bad" id="cmDel">🗑️ Delete</button>', (p) => {
    $('#cmPin', p).onclick = () => { c.pin = !c.pin; saveConvs(); touchLocal(); closeSheet(); renderDrawer(); };
    $('#cmRen', p).onclick = () => { const t = prompt('Kotha peru:', c.title); if (t && t.trim()) { c.title = t.trim().slice(0, 60); c.t = now(); saveConvs(); touchLocal(); } closeSheet(); renderDrawer(); };
    $('#cmDel', p).onclick = () => {
      if (!confirm('"' + c.title + '" delete cheyyala?')) return;
      convs = convs.filter((x) => x.id !== id); deletedConvs.push(id); store.set('sai_conv_del', deletedConvs);
      if (!convs.length) convs.push({ id: 'c' + now(), title: 'Kotha chat', t: now(), pin: false, msgs: [] });
      if (curConv === id) { curConv = convs.slice().sort((a, b) => b.t - a.t)[0].id; chat = convs.find((x) => x.id === curConv).msgs; renderChat(); }
      saveConvs(); touchLocal(); closeSheet(); renderDrawer();
    };
  });
}
function closeDrawer() { const d = document.getElementById('drawer'); if (d) d.classList.remove('show'); }
function openDrawer() { buildDrawer(); renderDrawer(); document.getElementById('drawer').classList.add('show'); }
function buildDrawer() {
  if (document.getElementById('drawer')) return;
  const css = document.createElement('style'); css.textContent =
    '#drawer{position:fixed;inset:0;z-index:9;display:none}#drawer.show{display:block}#drawer .dim{position:absolute;inset:0;background:rgba(0,0,0,.55)}' +
    '#drawer .dw{position:absolute;left:0;top:0;bottom:0;width:min(84vw,340px);background:var(--bg2);display:flex;flex-direction:column;padding-top:max(10px,env(safe-area-inset-top));box-shadow:4px 0 20px rgba(0,0,0,.4);animation:dwIn .18s ease-out}' +
    '@keyframes dwIn{from{transform:translateX(-100%)}to{transform:none}}' +
    '#drawer .dtop{display:flex;align-items:center;gap:6px;padding:6px 14px}#drawer .dtop b{flex:1;font-size:20px}' +
    '#drawer .dsr{margin:4px 14px 6px;padding:9px 12px;border-radius:20px;border:1px solid var(--bd);background:var(--bg);color:var(--fg);font:inherit;font-size:15px}' +
    '#drawer .dscroll{flex:1;overflow-y:auto;padding:0 8px 90px}' +
    '#drawer .dit{display:flex;align-items:center;gap:12px;width:100%;padding:11px 10px;border:0;background:none;color:var(--fg);font:inherit;font-size:16px;text-align:left;border-radius:10px;cursor:pointer}' +
    '#drawer .dit:active,#drawer .dit.on{background:var(--bg3)}#drawer .dit .ic{width:24px;text-align:center;font-size:19px}' +
    '#drawer .dsec{font-size:13px;color:var(--mut);margin:14px 10px 4px;font-weight:600}' +
    '#drawer .cv{display:flex;align-items:center}#drawer .cv .dit{flex:1;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;display:block;font-size:15px}#drawer .cv .more{background:none;border:0;color:var(--mut);font-size:18px;padding:8px}' +
    '#drawer .dbot{position:absolute;left:0;right:0;bottom:0;display:flex;align-items:center;gap:10px;padding:10px 14px max(12px,env(safe-area-inset-bottom));background:linear-gradient(transparent,var(--bg2) 30%)}' +
    '#drawer .newc{background:var(--acc);color:#fff;border:0;border-radius:22px;padding:11px 18px;font:inherit;font-size:16px;font-weight:600;cursor:pointer}' +
    '#drawer .av{margin-left:auto;width:44px;height:44px;border-radius:50%;border:0;background:var(--bg3);color:var(--fg);font-weight:700;font-size:15px;cursor:pointer}' +
    '#drawer .own{border:1px dashed var(--acc);border-radius:12px;margin:10px 4px;padding:4px}';
  document.head.appendChild(css);
  const d = document.createElement('div'); d.id = 'drawer';
  d.innerHTML = '<div class="dim"></div><div class="dw"><div class="dtop"><b>🤖 Sai Agent</b><button class="ib" id="dwX">✕</button></div>' +
    '<input class="dsr" id="dwSearch" type="search" placeholder="🔍 Chats lo vetuku…"><div class="dscroll" id="dwBody"></div>' +
    '<div class="dbot"><button class="newc" id="dwNew">✏️ New chat</button><button class="av" id="dwAv"></button></div></div>';
  document.body.appendChild(d);
  d.querySelector('.dim').onclick = closeDrawer; $('#dwX', d).onclick = closeDrawer; $('#dwNew', d).onclick = newChat;
  $('#dwSearch', d).oninput = () => renderDrawer();
  $('#dwAv', d).onclick = () => { if (S.puterUser) openProfile(); else cloudLogin(); };
  $('#dwBody', d).addEventListener('click', (e) => {
    const b = e.target.closest('[data-a]'); if (!b) return; const a = b.dataset.a, id = b.dataset.id;
    if (a === 'open') openConv(id); else if (a === 'more') convMenu(id);
    else if (a === 'apps') { closeDrawer(); openApps(); } else if (a === 'img') { closeDrawer(); const i = $('#inp'); i.value = '/img '; i.focus(); }
    else if (a === 'mem') { closeDrawer(); openMemory(); } else if (a === 'todo') { closeDrawer(); openTodos(); }
    else if (a === 'set') { closeDrawer(); openSettings(false); } else if (a === 'health') { closeDrawer(); openHealth(); }
    else if (a === 'voice') { S.tts = !S.tts; saveSettings(); if (!S.tts && window.speechSynthesis) speechSynthesis.cancel(); toast(S.tts ? '🔊 Voice ON – replies voice lo chepta' : '🔇 Voice OFF'); renderDrawer(); }
    else if (a === 'lang') openLang();
    else if (a === 'deep') { S.deepResearch = S.deepResearch === false; saveSettings(); toast(S.deepResearch ? '🔎 Deep research ON (web + news + social)' : 'Deep research OFF (fast)'); renderDrawer(); }
    else if (a === 'dev') { localStorage.setItem('sai_dev', isDev() ? '0' : '1'); toast(isDev() ? '🧪 Test mode ON – reload chestunna' : 'Test mode OFF – live version'); setTimeout(() => location.reload(), 900); }
    else if (a === 'pub') { closeDrawer(); if (confirm('Test lo unna anni changes ni ANDARI users ki publish cheyyala?')) publishAll(); }
    else if (a === 'login') cloudLogin();
  });
}
function openLang() {
  openSheet(head('🌐 Reply language') + '<div class="hint">AI ee language lo simple ga cheptundi, voice kuda ide language lo.</div>' +
    Object.keys(LANGS).map((k) => '<button class="btn' + ((S.lang || 'auto') === k ? ' pri' : '') + '" data-l="' + k + '">' + LANGS[k][0] + '</button>').join(''), (p) => {
    p.querySelectorAll('[data-l]').forEach((b) => { b.onclick = () => { S.lang = b.dataset.l; saveSettings(); touchLocal(); closeSheet(); toast('🌐 ' + LANGS[S.lang][0]); renderDrawer(); }; });
  });
}
function openProfile() {
  openSheet(head('👤 ' + esc(S.puterUser)) + '<div class="hint">Mee chats, history, memory mee own free cloud (Puter) lo auto save avtayi. Ye phone lo login aina vastayi.</div>' +
    '<p>💬 ' + convs.length + ' chats · ' + (isOwner() ? '👑 Owner' : 'User') + '</p><button class="btn pri" id="pfSync">☁️ Ippude sync</button><button class="btn bad" id="pfOut">🚪 Logout</button>', (p) => {
    $('#pfSync', p).onclick = () => { closeSheet(); closeDrawer(); cloudSync(true); };
    $('#pfOut', p).onclick = () => { closeSheet(); cloudLogout(); };
  });
}
function renderDrawer() {
  const body = document.getElementById('dwBody'); if (!body) return;
  const q = (($('#dwSearch') || {}).value || '').trim().toLowerCase();
  const it = (a, ic, t, on) => '<button class="dit' + (on ? ' on' : '') + '" data-a="' + a + '"><span class="ic">' + ic + '</span>' + t + '</button>';
  let h = '';
  if (!q) {
    h += it('img', '🖼️', 'Images') + it('apps', '📱', 'Apps / Library') + it('mem', '🧠', 'Memory') + it('todo', '✅', 'To-dos') +
      it('lang', '🌐', 'Language: ' + LANGS[S.lang || 'auto'][0]) + it('voice', S.tts ? '🔊' : '🔇', 'Voice explain: ' + (S.tts ? 'ON' : 'OFF'), S.tts) +
      it('deep', '🔎', 'Deep research: ' + (S.deepResearch !== false ? 'ON' : 'OFF'), S.deepResearch !== false) + it('set', '⚙️', 'Settings') + it('health', '🩺', 'Health');
    if (isOwner()) h += '<div class="own"><div class="dsec" style="margin-top:6px">👑 Owner (meeku matrame)</div>' + it('dev', '🧪', 'Test mode: ' + (isDev() ? 'ON' : 'OFF'), isDev()) + it('pub', '🚀', 'Publish to all users') + '</div>';
    if (!S.puterUser) h += it('login', '👤', 'Login – chats cloud lo save');
  }
  const match = (c) => !q || c.title.toLowerCase().indexOf(q) > -1 || c.msgs.some((m) => String(m.content || '').toLowerCase().indexOf(q) > -1);
  const list = convs.filter((c) => (c.msgs.length || c.id === curConv) && match(c)).sort((a, b) => b.t - a.t);
  const row = (c) => '<div class="cv"><button class="dit' + (c.id === curConv ? ' on' : '') + '" data-a="open" data-id="' + esc(c.id) + '">' + esc(c.title || 'Kotha chat') + '</button><button class="more" data-a="more" data-id="' + esc(c.id) + '">⋯</button></div>';
  const pins = list.filter((c) => c.pin), rest = list.filter((c) => !c.pin);
  if (pins.length) h += '<div class="dsec">Pinned</div>' + pins.map(row).join('');
  h += '<div class="dsec">Chats</div>' + (rest.length ? rest.map(row).join('') : '<div class="hint" style="padding:8px 10px">' + (q ? 'Emi dorakaledu' : 'Inka chats levu') + '</div>');
  body.innerHTML = h;
  const av = document.getElementById('dwAv');
  if (av) { av.textContent = S.puterUser ? S.puterUser.replace(/[^a-z0-9]/gi, '').slice(0, 2).toUpperCase() || '👤' : '👤'; av.title = S.puterUser ? S.puterUser : 'Login'; }
}
function drawerBoot() {
  if (!document.getElementById('saiFitCss')) { const st = document.createElement('style'); st.id = 'saiFitCss'; st.textContent = 'html,body{overflow-x:hidden;max-width:100vw}#app{width:100%;overflow:hidden}header{overflow-x:auto;overflow-y:hidden;scrollbar-width:none;-webkit-overflow-scrolling:touch;overscroll-behavior-x:contain}header::-webkit-scrollbar{display:none}header>*{flex:none}header h1{flex:1 0 auto}#msgs{overflow-x:hidden}.msg{min-width:0}#bMenu{position:sticky;left:0;z-index:1;background:var(--bg2)}'; document.head.appendChild(st); }
  const h = document.querySelector('header'); if (!h || document.getElementById('bMenu')) return;
  const b = document.createElement('button'); b.className = 'ib'; b.id = 'bMenu'; b.title = 'Menu'; b.textContent = '☰'; b.onclick = openDrawer;
  h.insertBefore(b, h.firstChild);
  // floating New chat button: right edge, middle of the screen
  if (!document.getElementById('bNewChat')) {
    const st2 = document.createElement('style'); st2.textContent = '#msgs{padding-right:58px}#bNewChat{position:fixed;right:8px;top:50%;transform:translateY(-50%);z-index:15;width:44px;height:44px;border-radius:50%;border:1px solid var(--bd);background:var(--bg2);color:var(--fg);font-size:20px;box-shadow:0 2px 10px rgba(0,0,0,.25);cursor:pointer;opacity:.92}#bNewChat:active{transform:translateY(-50%) scale(.92)}.msg .reply-btn{float:right;background:transparent;border:none;cursor:pointer;opacity:.7;font-size:.9em;margin-left:6px;color:var(--acc)}.rq{display:block;font-size:12px;opacity:.75;border-left:3px solid var(--acc);padding:2px 8px;margin-bottom:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}'; document.head.appendChild(st2);
    const nb = document.createElement('button'); nb.id = 'bNewChat'; nb.title = 'New chat'; nb.setAttribute('aria-label', 'New chat'); nb.textContent = '➕';
    nb.onclick = () => { if (busy) return; newChat(); toast('➕ New chat'); };
    document.body.appendChild(nb);
  }
  // swipe from left edge opens it
  let sx = -1, sy = 0;
  document.addEventListener('touchstart', (e) => { const t = e.touches[0]; sx = t.clientX < 24 ? t.clientX : -1; sy = t.clientY; }, { passive: true });
  document.addEventListener('touchend', (e) => { if (sx < 0) return; const t = e.changedTouches[0]; if (t.clientX - sx > 70 && Math.abs(t.clientY - sy) < 60) openDrawer(); sx = -1; }, { passive: true });
  syncDevFlag();
  if (localStorage.getItem('sai_dev_skip') && isOwner() && localStorage.getItem('sai_dev_skip_seen') !== localStorage.getItem('sai_dev_skip')) { const v = localStorage.getItem('sai_dev_skip'); localStorage.setItem('sai_dev_skip_seen', v); setTimeout(() => addSys('⚠️ Test version v' + v + ' boot avvaledu – live version ni chupistunna. Users ki emi kaaledu. Malli cheppandi, vere vidhanga chesta.'), 1500); }
  if (window.__SAI_DEV_VER) setTimeout(() => toast('🧪 Test version v' + window.__SAI_DEV_VER + ' (meeku matrame)', 3000), 1200);
}

async function puterChat(messages, onToken) {
  const p = await puterReady(); if (!p) throw new HttpError(401, 'Puter connect avvaledu');
  const msgs = messages.map((m) => ({ role: m.role, content: typeof m.content === 'string' ? m.content : m.content.filter((c) => c.type === 'text').map((c) => c.text).join('\n') }));
  const resp = await p.ai.chat(msgs, { stream: true });
  let full = '';
  for await (const part of resp) { if (part && part.text) { full += part.text; onToken && onToken(full); } }
  return full;
}
async function puterVideo(idea, img) {
  const p = await puterReady(); if (!p) return null;
  setStatus('🎬 Real AI video create avthondi (Puter)… 1-5 nimishalu pattochu');
  const opts = { model: 'minimax-h3-lite', seconds: 5, size: '480p', width: 9, height: 16 };
  if (img) opts.input_reference = img;
  const v = await p.ai.txt2vid(idea, opts);
  return v && (v.src || String(v));
}
let lastEditOut = null;
async function makeVideo(idea, img) {
  if (busy) { toast('Konchem wait – inka pani avthondi'); return; }
  // "naa photo tho nannu Ramudu ga" -> first change the person into that character (same face), then animate that picture
  if (img && /\b(as|into|like|character|charector|role|avatar|lord|god|ramudu|ramudiga|rama|krishna|shiva|hanuman|hero|ga marchu|ga chupinchu|laaga|la)\b/i.test(idea)) {
    lastEditOut = null;
    await editImage('Transform this exact person into ' + idea + '. Keep the SAME face and identity, full costume and background of that character, photorealistic, cinematic film still', img);
    if (lastEditOut) { try { const im = await loadImage(lastEditOut); const c = document.createElement('canvas'); const k = Math.min(1, 1024 / Math.max(im.width, im.height)); c.width = im.width * k; c.height = im.height * k; c.getContext('2d').drawImage(im, 0, 0, c.width, c.height); img = c.toDataURL('image/jpeg', 0.9); } catch (_) { img = lastEditOut; } }
  }
  if (S.useHF !== false) {
    setBusy(true);
    const card = document.createElement('div'); card.className = 'msg bot'; card.innerHTML = '<b>🎬 AI Video (free HF GPU): ' + esc(idea) + '</b>';
    statusEl = document.createElement('div'); statusEl.className = 'meta'; card.appendChild(statusEl); msgsEl().appendChild(card); scrollDown();
    const t0 = now(); const tick = setInterval(() => setStatus('🎬 Real AI motion video avthondi… ' + Math.round((now() - t0) / 1000) + 's (app open lo unchandi)'), 1000);
    let src = null, err = '';
    try { src = await hfVideo(idea, img); } catch (e) { err = (e && e.message) || String(e); }
    clearInterval(tick); statusEl.remove(); statusEl = null; setBusy(false);
    if (src) {
      const v = document.createElement('video'); v.className = 'vid'; v.src = src; v.controls = true; v.playsInline = true; v.loop = true; card.appendChild(v);
      const a = document.createElement('a'); a.href = src; a.target = '_blank'; a.rel = 'noopener'; a.download = 'sai-video.mp4'; a.className = 'btn pri'; a.style.display = 'inline-block'; a.style.marginTop = '6px'; a.textContent = '⬇️ Download / open'; card.appendChild(a);
      chat.push({ role: 'assistant', content: '🎬 AI video: ' + idea + '\n' + src, t: now(), via: 'HF Wan 2.2' }); saveChat(); scrollDown();
      return;
    }
    card.remove();
    if (err === 'quota') addSys(S.hfToken ? '💡 Ee roju HF free GPU aipoyindi (repu reset). Next option try chestunna.' : '💡 HF free GPU ee roju aipoyindi. Settings lo free HF token pedithe ekkuva vastundi. Next option try chestunna.');
    else logHealth('warn', 'HF video: ' + err);
  }
  if (puterOk()) {
    setBusy(true);
    const card = document.createElement('div'); card.className = 'msg bot'; card.innerHTML = '<b>🎬 AI Video: ' + esc(idea) + '</b>';
    statusEl = document.createElement('div'); statusEl.className = 'meta'; card.appendChild(statusEl);
    msgsEl().appendChild(card); scrollDown();
    const t0 = now(); const tick = setInterval(() => setStatus('🎬 Real AI video avthondi… ' + Math.round((now() - t0) / 1000) + 's (app open lo unchandi)'), 1000);
    let src = null, err = '';
    try { src = await puterVideo(idea, img); } catch (e) { try { puterFail(e); } catch (_) {} err = (e && (e.code || '')) + ' ' + (e && (e.message || e.error) || ''); }
    clearInterval(tick); statusEl.remove(); statusEl = null; setBusy(false);
    if (src) {
      const v = document.createElement('video'); v.className = 'vid'; v.src = src; v.controls = true; v.playsInline = true; card.appendChild(v);
      const a = document.createElement('a'); a.href = src; a.target = '_blank'; a.rel = 'noopener'; a.download = 'sai-ai-video.mp4'; a.className = 'btn pri'; a.style.display = 'inline-block'; a.style.marginTop = '6px'; a.textContent = '⬇️ Download / open'; card.appendChild(a);
      chat.push({ role: 'assistant', content: '🎬 AI video chesa: ' + idea + '\n' + src, t: now(), via: 'Puter · minimax-h3-lite' }); saveChat(); scrollDown();
      return;
    }
    card.remove();
    addSys(/insufficient/i.test(err) ? '💡 Puter free credits ee nela aipoyayi – free slideshow video chestunna.' : '⚠️ AI video avvaledu (' + err.trim().slice(0, 120) + ') – free slideshow video chestunna.');
  }
  if (S.hfToken) { addSys('🎬 Real AI video ippudu avvaledu – free GPU ee roju busy/limit. Repu malli try cheyyandi.'); return; }
  hfTokenFlow(idea, img);
}
/* free HF token: opens HF page, user taps Create + Copy, app reads it from clipboard by itself, saves, and retries the video */
function hfTokenFlow(idea, img) {
  const card = document.createElement('div'); card.className = 'msg sys';
  card.innerHTML = '🎬 Free GPU limit aipoyindi. Free HF token tho ekkuva videos vastayi.<br><button class="btn pri">🔑 Free token teesuko (auto)</button>';
  msgsEl().appendChild(card); scrollDown();
  card.querySelector('button').onclick = () => {
    window.open('https://huggingface.co/settings/tokens/new?tokenType=read&tokenName=sai-agent', '_blank');
    toast('Create token → Copy nokkandi, tarvata app ki tirigi randi');
    const grab = async () => {
      if (document.visibilityState !== 'visible') return;
      let t = ''; try { t = (await navigator.clipboard.readText() || '').trim(); } catch (_) {}
      if (/^hf_[A-Za-z0-9]{20,}$/.test(t)) {
        document.removeEventListener('visibilitychange', grab); window.removeEventListener('focus', grab);
        S.hfToken = t; saveSettings(); card.innerHTML = '✅ HF token save ayyindi. Video malli chestunna…';
        try { await navigator.clipboard.writeText(''); } catch (_) {}
        makeVideo(idea, img);
      }
    };
    document.addEventListener('visibilitychange', grab); window.addEventListener('focus', grab);
  };
}
async function puterPublish(app) {
  const p = await puterReady(); if (!p) throw new Error('Settings lo Puter connect cheyyandi (free) leda GitHub token pettandi');
  const dir = 'SaiApps/' + app.slug;
  try { await p.fs.mkdir(dir, { createMissingParents: true }); } catch (_) {}
  await p.fs.write(dir + '/index.html', app.html, { overwrite: true });
  if (!app.puterSub) {
    const sub = ('sai-' + app.slug).slice(0, 40) + '-' + Math.random().toString(36).slice(2, 6);
    const site = await p.hosting.create(sub, dir);
    app.puterSub = site.subdomain || sub;
  }
  return 'https://' + app.puterSub + '.puter.site';
}

/* ================= /app : AI builds a full single-file app, preview + download + publish ================= */
const K_APPS = 'sai_apps';
function extractHtml(t) {
  const m = String(t).match(/```html?\s*\n([\s\S]*?)```/i) || String(t).match(/```html?\s*\n([\s\S]*)$/i);
  let h = m ? m[1] : (/<html[\s>]/i.test(t) ? t.slice(t.search(/<!doctype|<html/i)) : '');
  return h.trim();
}
function slugify(s) { return (String(s).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 30)) || ('app-' + Date.now()); }
async function buildApp(desc, base) {
  if (busy) { toast('Konchem wait – inka pani avthondi'); return; }
  setBusy(true); curAbort = new AbortController();
  const card = document.createElement('div'); card.className = 'msg bot cursor'; card.innerHTML = '<b>🛠️ ' + (base ? 'App maarustunna: ' : 'App build: ') + esc(desc) + '</b>';
  statusEl = document.createElement('div'); statusEl.className = 'meta'; card.appendChild(statusEl);
  msgsEl().appendChild(card); scrollDown();
  try {
    const sys = 'You are a senior front-end engineer. Build a COMPLETE, working, beautiful, mobile-first single-file web app. ' +
      'Output ONLY one ```html code block containing the full file (<!doctype html> ... </html>) with all CSS and JS inline. ' +
      'No external libraries unless from a CDN like cdn.jsdelivr.net. Use localStorage to save user data. Make it work offline after load. ' +
      'Make buttons big for phones. UI text in simple English or Tenglish as the request suggests. No placeholders or TODOs – everything must work. Put <title> with a short app name. ' +
      'If the app needs AI (chat, image generation, image understanding, text-to-speech), use Puter.js: <script src="https://js.puter.com/v2/"></script> then puter.ai.chat(prompt), puter.ai.txt2img(prompt), puter.ai.txt2speech(text) – free, no API key.';
    const msgs = [{ role: 'system', content: sys }];
    if (base) msgs.push({ role: 'user', content: 'Current app code:\n```html\n' + base.html + '\n```' }, { role: 'user', content: 'Change it: ' + desc + '\nReturn the FULL updated file.' });
    else msgs.push({ role: 'user', content: desc });
    let latest = '';
    const res = await callLLM(msgs, (f) => { latest = f; setStatus('✍️ Code raastunna… ' + Math.round(f.length / 1024) + ' KB'); }, curAbort.signal, { prefer: S.geminiKey ? 'gemini' : null, timeoutMs: 120000, temperature: 0.3, maxTokens: 32000 });
    const html = extractHtml(res.text);
    if (!html || html.length < 200) throw new Error('AI full code ivvaledu. Malli try cheyyandi (Gemini key unte better).');
    const tm = html.match(/<title>([^<]*)<\/title>/i);
    const name = (tm && tm[1].trim()) || (base && base.name) || desc.slice(0, 30);
    const apps = store.get(K_APPS, []);
    const app = { id: base ? base.id : String(now()), name, slug: base ? base.slug : slugify(name), desc, html, t: now(), via: res.provider.name + ' · ' + res.provider.model, url: base ? base.url : '' };
    const i = apps.findIndex((a) => a.id === app.id); if (i > -1) apps[i] = app; else apps.push(app);
    while (apps.length > 12) apps.shift();
    if (!store.set(K_APPS, apps)) { apps.splice(0, apps.length - 3); store.set(K_APPS, apps); }
    card.remove();
    chat.push({ role: 'assistant', content: '✅ App ready: **' + name + '** (' + Math.round(html.length / 1024) + ' KB). Preview, download, publish – `/apps` lo untundi.', t: now(), via: app.via }); saveChat();
    const d = bubble(chat[chat.length - 1]);
    const bt = document.createElement('div'); bt.innerHTML = '<button class="btn pri">▶ Open app</button>'; bt.firstChild.onclick = () => showAppPreview(app); d.appendChild(bt);
    msgsEl().appendChild(d); scrollDown();
    showAppPreview(app);
  } catch (e) {
    card.remove(); addSys(e.name === 'AbortError' ? '⏹ App build aapesam' : '❌ App build fail: ' + e.message);
  } finally { statusEl = null; setBusy(false); }
}
function downloadText(name, text, type) { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type: type || 'text/html' })); a.download = name; document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000); }
function showAppPreview(app) {
  const saved = !!app.id;
  openSheet(head('📱 ' + esc(app.name)) +
    '<iframe class="appf" sandbox="allow-scripts allow-forms allow-modals allow-popups allow-downloads"></iframe>' +
    '<div><button class="btn" id="aDl">⬇️ Download</button>' + (saved ? '<button class="btn pri" id="aPub">🚀 Publish (live link)</button><button class="btn" id="aEd">✏️ Maarchu</button>' : '') + '<button class="btn" data-close>Close</button></div>' +
    (app.url ? '<div class="hint">Live: <a href="' + esc(app.url) + '" target="_blank" rel="noopener">' + esc(app.url) + '</a></div>' : '') +
    '<div class="hint" id="aMsg"></div>', (p) => {
    // sandboxed preview has no real localStorage -> give it a memory-only shim so apps don't crash (keys stay safe)
    const shim = '<script>(function(){try{window.localStorage.length;}catch(e){var m={},L={getItem:function(k){return k in m?m[k]:null},setItem:function(k,v){m[k]=String(v)},removeItem:function(k){delete m[k]},clear:function(){m={}},key:function(i){return Object.keys(m)[i]||null}};Object.defineProperty(L,"length",{get:function(){return Object.keys(m).length}});try{Object.defineProperty(window,"localStorage",{value:L});Object.defineProperty(window,"sessionStorage",{value:L});}catch(_){}}})();<\/script>';
    $('.appf', p).srcdoc = /<head[^>]*>/i.test(app.html) ? app.html.replace(/<head[^>]*>/i, (h) => h + shim) : shim + app.html;
    $('#aDl', p).onclick = () => downloadText((app.slug || 'app') + '.html', app.html);
    if (!saved) return;
    $('#aEd', p).onclick = () => { const w = prompt('Em maarchali?'); if (w && w.trim()) { closeSheet(); buildApp(w.trim(), app); } };
    $('#aPub', p).onclick = async () => {
      const msg = $('#aMsg', p);
      if (!ghReady()) {
        try { msg.textContent = '🚀 Puter lo free hosting…'; const url = await puterPublish(app); app.url = url; const apps = store.get(K_APPS, []); const i = apps.findIndex((a) => a.id === app.id); if (i > -1) { apps[i].url = url; apps[i].puterSub = app.puterSub; store.set(K_APPS, apps); } msg.innerHTML = '✅ Live: <a href="' + esc(url) + '" target="_blank" rel="noopener">' + esc(url) + '</a>'; }
        catch (e) { msg.textContent = '❌ ' + ((e && e.message) || e) + ' – Settings lo Puter connect cheyyandi (free) leda GitHub token pettandi.'; }
        return;
      }
      try {
        msg.textContent = '🚀 GitHub ki push chestunna…';
        const path = 'apps/' + app.slug + '/index.html';
        let sha; try { const cur = await ghGetFile(path); sha = cur.sha; } catch (_) {}
        await ghPutFile(path, app.html, sha, 'Sai Agent app: ' + app.name);
        app.url = 'https://' + S.ghOwner.toLowerCase() + '.github.io/' + S.ghRepo + '/apps/' + app.slug + '/';
        const apps = store.get(K_APPS, []); const i = apps.findIndex((a) => a.id === app.id); if (i > -1) { apps[i].url = app.url; store.set(K_APPS, apps); }
        msg.innerHTML = '✅ Publish ayyindi! 1-3 nimishallo live: <a href="' + esc(app.url) + '" target="_blank" rel="noopener">' + esc(app.url) + '</a>';
      } catch (e) { msg.textContent = '❌ Publish fail: ' + e.message; }
    };
  });
}
function openApps() {
  const apps = store.get(K_APPS, []).slice().reverse();
  openSheet(head('📱 Naa Apps') + (apps.length ? apps.map((a) => '<div class="li"><span class="tx"><b>' + esc(a.name) + '</b><br><span class="meta">' + esc(fmtTime(a.t)) + (a.url ? ' · live' : '') + '</span></span><button class="btn" data-o="' + esc(a.id) + '">Open</button><button class="x" data-d="' + esc(a.id) + '">🗑️</button></div>').join('') : '<p class="hint">Inka apps levu. `/app Telugu quiz game` try cheyyandi.</p>'), (p) => {
    p.querySelectorAll('[data-o]').forEach((b) => (b.onclick = () => showAppPreview(apps.find((a) => a.id === b.dataset.o))));
    p.querySelectorAll('[data-d]').forEach((b) => (b.onclick = () => { if (!confirm('Delete cheyyala?')) return; store.set(K_APPS, store.get(K_APPS, []).filter((a) => a.id !== b.dataset.d)); openApps(); }));
  });
}

/* ================= Commands ================= */
const HELP = `**Commands**
- \`/plugin list\` – auto ga add chesina features (off/on/del)
- \`/login\` · \`/logout\` · \`/sync\` – login cheste chats auto cloud save
- \`/new\` kotha chat · ☰ side bar lo anni chats
- \`/lang telugu\` (english, hindi, tamil…) · \`/voice on\`
- \`/publish\` – (owner) test changes andariki
- Just cheppandi: "nee lo X feature add cheyyi" → nannu nene upgrade chesukoni, test chesi, auto ga update avtanu (Settings lo GitHub token + Gemini key kavali)
- \`/web <question>\` – internet lo live ga vetiki cheptundi (news, results, prices). Auto ga kuda chestundi
- \`/news <topic>\` – latest news (topic lekapothe AP/India top news)
- \`/img <prompt>\` – image generate chestundi
- \`/video <idea>\` – AI images tho video (reel) chestundi, download cheyochu
- \`/app <em app kavali>\` – full app/website/game build chesi preview chupistundi, GitHub lo publish cheyochu
- \`/apps\` – nuvvu build chesina apps list
- 📎 photo + \`/edit <em cheyyalo>\` – mee photo edit/VFX (background, cartoon, fire, rain, neon, text: Sai…)
- \`/img 4 <idea>\` – 4 images okkesari (max 6). 'vertical', 'wide' ani rasthe aa size
- \`/videos 3 <idea>\` – okkesari chala videos (max 5)
- \`/slideshow <idea>\` – free AI-images slideshow video
- 📎 photo + \`/video <motion>\` – photo ni video ga marchu (Puter)
- ☁️ Settings lo Puter connect → real AI videos + free app hosting
- 📎 – photo (AI chustundi) leda code/text file attach
- \`/upgrade <em maarchali>\` – app ni AI tho improve chesi GitHub ki commit (Settings lo GitHub token kavali)
- \`/rollback\` – last upgrade ni venakki
- \`/clear\` – chat clear
- \`/export\` – data backup download
- \`/health\` – health panel
- \`/help\` – ee list

Tips: "Repu 8am ki amma ki call cheyyali gurthu cheyyi" ani cheppu → reminder. "Naa favourite food biryani" → gurthu pettukuntundi.`;
async function command(text) {
  const sp = text.indexOf(' ');
  const cmd = (sp > -1 ? text.slice(0, sp) : text).toLowerCase();
  const arg = sp > -1 ? text.slice(sp + 1).trim() : '';
  if (PLUG.cmds[cmd]) { try { await PLUG.cmds[cmd].fn(arg); } catch (e) { addSys('❌ ' + cmd + ' error: ' + e.message); logHealth('error', 'plugin cmd ' + cmd + ': ' + e.message); } return true; }
  switch (cmd) {
    case '/help': addSys(HELP + (Object.keys(PLUG.cmds).length ? '\n\n**🧩 Added features**\n' + Object.keys(PLUG.cmds).map((c) => '- `' + c + '` – ' + PLUG.cmds[c].desc).join('\n') : '')); return true;
    case '/clear': if (confirm('Chat motham clear cheyyala?')) { chat = []; saveChat(); renderChat(); } return true;
    case '/export': exportData(); return true;
    case '/health': openHealth(); return true;
    case '/img': case '/image': {
      if (!arg) { addSys('Usage: `/img a cute cat on a bike`'); return true; }
      const um = { role: 'user', content: text, t: now() }; chat.push(um); msgsEl().appendChild(bubble(um));
      const nm = arg.match(/^(\d)\s+(.+)/); const cnt = nm ? Math.min(6, Math.max(1, +nm[1])) : 1; const want = nm ? nm[2] : arg;
      const pr = await exactPrompt(want); const base = Math.floor(Math.random() * 1e8);
      const am = { role: 'assistant', content: '🎨 ' + want + (pr !== want ? '\n_(' + pr + ')_' : ''), images: Array.from({ length: cnt }, (_, i) => imgUrl(pr, base + i * 7919)), t: now(), via: 'Free image (Pollinations → HF → Puter)' };
      chat.push(am); saveChat(); msgsEl().appendChild(bubble(am)); scrollDown();
      return true;
    }
    case '/video': case '/reel': if (!arg) { addSys('Usage: `/video Godavari sunset lo boat journey`'); return true; } { const um = { role: 'user', content: text, t: now() }; chat.push(um); saveChat(); msgsEl().appendChild(bubble(um)); } await makeVideo(arg); return true;
    case '/app': case '/build': if (!arg) { addSys('Usage: `/app Telugu quiz game with score`'); return true; } { const um = { role: 'user', content: text, t: now() }; chat.push(um); saveChat(); msgsEl().appendChild(bubble(um)); } await buildApp(arg); return true;
    case '/apps': openApps(); return true;
    case '/web': case '/search': case '/news': { const q = arg || (cmd === '/news' ? 'today top news Andhra Pradesh India' : ''); if (!q) { addSys('Usage: `/web Guntakal municipal chairman 2026` leda `/news cricket`'); return true; } const um = { role: 'user', content: text, t: now() }; chat.push(um); saveChat(); msgsEl().appendChild(bubble(um)); scrollDown(); await ask(false, { forceWeb: true, news: cmd === '/news', query: cmd === '/news' ? q + ' latest news' : q }); return true; }
    case '/videos': { const mm = arg.match(/^(\d+)\s+(.+)/); if (!mm) { addSys('Usage: `/videos 3 Godavari boat journey`'); return true; } const um = { role: 'user', content: text, t: now() }; chat.push(um); saveChat(); msgsEl().appendChild(bubble(um)); await makeVideosMany(+mm[1], mm[2]); return true; }
    case '/slideshow': if (!arg) { addSys('Usage: `/slideshow Hyderabad trip memories`'); return true; } await makeSlideshow(arg); return true;
    case '/upgrade': await upgrade(arg); return true;
    case '/plugin': case '/plugins': case '/features': await pluginCmd(arg); return true;
    case '/rollback': await rollback(); return true;
    case '/login': await cloudLogin(); return true;
    case '/logout': await cloudLogout(); return true;
    case '/sync': await cloudSync(true); return true;
    case '/new': newChat(); return true;
    case '/publish': await publishAll(); return true;
    case '/lang': if (arg && LANGS[arg.toLowerCase()]) { S.lang = arg.toLowerCase(); saveSettings(); addSys('🌐 Language: ' + LANGS[S.lang][0]); } else openLang(); return true;
    case '/voice': S.tts = arg ? !/off/i.test(arg) : !S.tts; saveSettings(); addSys(S.tts ? '🔊 Voice ON' : '🔇 Voice OFF'); return true;
    default: return false; // unknown -> send to AI as normal text
  }
}

/* ================= Voice ================= */
let rec = null, recOn = false;
function toggleMic() {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) { toast('Ee browser lo mic support ledu 😕'); return; }
  if (recOn && rec) { rec.stop(); return; }
  rec = new SR();
  rec.lang = S.voiceLang || 'te-IN';
  rec.interimResults = true; rec.continuous = false;
  const inp = $('#inp'); const base = inp.value ? inp.value + ' ' : '';
  rec.onresult = (e) => { let t = ''; for (let i = 0; i < e.results.length; i++) t += e.results[i][0].transcript; inp.value = base + t; autoGrow(); };
  rec.onerror = (e) => { toast('Mic error: ' + e.error); };
  rec.onend = () => { recOn = false; $('#mic').classList.remove('on'); if ($('#inp').value.trim() && S.autoSendVoice) send(); };
  try { rec.start(); recOn = true; $('#mic').classList.add('on'); toast('🎤 Matladandi… (' + rec.lang + ')', 1500); } catch (e) { toast('Mic start avvaledu: ' + e.message); }
}
const LANGS = { auto: ['Auto (user laage)', ''], tenglish: ['Tenglish', 'en-IN'], telugu: ['తెలుగు Telugu', 'te-IN'], english: ['English', 'en-IN'], hindi: ['हिंदी Hindi', 'hi-IN'], tamil: ['தமிழ் Tamil', 'ta-IN'], kannada: ['ಕನ್ನಡ Kannada', 'kn-IN'], malayalam: ['മലയാളം Malayalam', 'ml-IN'] };
const LANG_NAME = { tenglish: 'Tenglish (Telugu words written in English letters, mixed with simple English)', telugu: 'Telugu script (తెలుగు లిపి)', english: 'simple English', hindi: 'Hindi (Devanagari script)', tamil: 'Tamil script', kannada: 'Kannada script', malayalam: 'Malayalam script' };
function langRule() {
  const l = S.lang || 'auto';
  return l === 'auto' ? '' : '\n\nLANGUAGE (user selected, must follow): Always write your reply in ' + LANG_NAME[l] + ', with very simple everyday words, even if the user or the web results use another language. Keep names, numbers and code as they are.';
}
function speak(text) {
  try {
    if (!window.speechSynthesis) return;
    speechSynthesis.cancel();
    const clean = text.replace(/```[\s\S]*?```/g, ' code ').replace(/\[([^\]]*)\]\([^)]*\)/g, '$1').replace(/https?:\/\/\S+/g, '').replace(/🌐 \*\*Sources:\*\*[\s\S]*$/, '').replace(/[*_`#>|]/g, '').replace(/\s+/g, ' ').trim().slice(0, 4000);
    if (!clean) return;
    let lang = (LANGS[S.lang] || [])[1] || '';
    if (!lang) lang = /[\u0C00-\u0C7F]/.test(clean) ? 'te-IN' : /[\u0900-\u097F]/.test(clean) ? 'hi-IN' : /[\u0B80-\u0BFF]/.test(clean) ? 'ta-IN' : /[\u0C80-\u0CFF]/.test(clean) ? 'kn-IN' : /[\u0D00-\u0D7F]/.test(clean) ? 'ml-IN' : 'en-IN';
    const voices = speechSynthesis.getVoices();
    const v = voices.find((x) => x.lang && x.lang.replace('_', '-').toLowerCase() === lang.toLowerCase()) || voices.find((x) => x.lang && x.lang.toLowerCase().startsWith(lang.slice(0, 2)));
    if (!v && lang !== 'en-IN' && !speak._warned) { speak._warned = 1; toast('🔊 Ee phone lo ' + lang + ' voice ledu – Settings → Text-to-speech lo install cheyyandi', 4000); }
    // Android stops long speech, so speak sentence by sentence
    const parts = clean.match(/[^.!?।\n]{1,220}[.!?।]?/g) || [clean];
    parts.forEach((pt) => { const u = new SpeechSynthesisUtterance(pt.trim()); u.lang = lang; if (v) u.voice = v; u.rate = 1; speechSynthesis.speak(u); });
  } catch (e) { logHealth('warn', 'TTS: ' + e.message); }
}

/* ================= Reminders ================= */
async function notify(title, body) {
  try {
    if (!('Notification' in window) || Notification.permission !== 'granted') return false;
    const reg = navigator.serviceWorker && (await navigator.serviceWorker.getRegistration());
    if (reg) { await reg.showNotification(title, { body, icon: 'icon-192.png', badge: 'icon-192.png', tag: 'sai-' + now(), vibrate: [200, 100, 200] }); return true; }
    new Notification(title, { body, icon: 'icon-192.png' }); return true;
  } catch (e) { logHealth('warn', 'Notification: ' + e.message); return false; }
}
function checkReminders() {
  let changed = false;
  todos.forEach((t) => {
    if (!t.done && t.due && !t.notified && t.due <= now()) {
      t.notified = true; changed = true;
      notify('⏰ Sai Agent reminder', t.text);
      toast('⏰ Reminder: ' + t.text, 6000);
      try { navigator.vibrate && navigator.vibrate([300, 100, 300]); } catch (_) {}
      addSys('⏰ **Reminder:** ' + t.text);
    }
  });
  if (changed) { saveTodos(); renderTodoBadge(); }
}
function renderTodoBadge() { const n = todos.filter((t) => !t.done).length; $('#bTodo').textContent = n ? '✅' + n : '✅'; }

/* ================= Sheets / panels ================= */
function openSheet(html, onMount) {
  const sh = $('#sheet'), p = $('#panel');
  p.innerHTML = html; sh.classList.add('show');
  p.querySelectorAll('[data-close]').forEach((b) => (b.onclick = closeSheet));
  if (onMount) onMount(p);
}
function closeSheet() { $('#sheet').classList.remove('show'); $('#panel').innerHTML = ''; }
const head = (t) => '<h2><span>' + t + '</span><button class="ib" data-close>✕</button></h2>';

/* ---- Settings ---- */
function openSettings(first) {
  const html = head(first ? '👋 Welcome! Setup cheddam' : '⚙️ Settings') +
  (first ? '<p class="hint" style="font-size:14px">Free AI keys pettandi. Keys ee phone lo ne (localStorage) untayi – AI provider ki tappa ekkadiki vellavu. Key lekapoyina Pollinations (free, slow) tho pani chestundi.</p>' : '') +
  '<h3>🔑 AI Keys</h3>' +
  '<label>Groq API key (main, fast)</label><input id="sGroq" type="password" autocomplete="off" placeholder="gsk_..." value="' + esc(S.groqKey) + '">' +
  '<div class="hint">Free key: <a href="https://console.groq.com/keys" target="_blank" rel="noopener">console.groq.com/keys</a> → Create API Key → copy</div>' +
  '<label>Gemini API key (backup)</label><input id="sGem" type="password" autocomplete="off" placeholder="AIza..." value="' + esc(S.geminiKey) + '">' +
  '<div class="hint">Free key: <a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener">aistudio.google.com/apikey</a> → Create API key</div>' +
  '<label>OpenRouter key (optional backup 2)</label><input id="sOr" type="password" autocomplete="off" placeholder="sk-or-..." value="' + esc(S.orKey) + '">' +
  '<div class="hint"><a href="https://openrouter.ai/keys" target="_blank" rel="noopener">openrouter.ai/keys</a> – ":free" models matrame vaadandi</div>' +
  '<div class="tog"><input type="checkbox" id="sPol" ' + (S.usePollinations !== false ? 'checked' : '') + '><span>Key lekapothe Pollinations (no-key, slow) last option ga vaadu</span></div>' +
  '<h3>🧩 Models</h3>' +
  '<label>Groq models (order lo, comma tho)</label><input id="sGroqM" value="' + esc(S.groqModels) + '">' +
  '<label>Gemini models (order lo, comma tho)</label><input id="sGemM" value="' + esc(S.geminiModel) + '">' +
  '<label>OpenRouter model</label><input id="sOrM" value="' + esc(S.orModel) + '">' +
  '<h3>🔗 Google (Calendar + Gmail, free)</h3>' +
  '<div class="hint">Google Cloud lo free OAuth Client ID (Web) create chesi ikkada pettandi. Appudu app direct ga Calendar lo add chestundi, Gmail nunchi pamputundi.</div>' +
  '<label>Google Client ID</label><input id="sGcid" autocomplete="off" placeholder="....apps.googleusercontent.com" value="' + esc(S.gClientId) + '">' +
  '<h3>🎬 Hugging Face – free daily video GPU</h3>' +
  '<div class="hint">Real AI motion videos, roju free (token lekapothe ~2 min GPU, free token tho ~5 min, prathi roju reset). Token: <a href="https://huggingface.co/settings/tokens" target="_blank" rel="noopener">huggingface.co/settings/tokens</a> → Create token → Read.</div>' +
  '<label>HF token (optional, free)</label><input id="sHf" type="password" autocomplete="off" placeholder="hf_..." value="' + esc(S.hfToken) + '">' +
  '<label>Video Space (maarchakandi)</label><input id="sHfS" value="' + esc(S.hfSpace || HF_SPACE_DEF) + '">' +
  '<div class="tog"><input type="checkbox" id="sHfOn" ' + (S.useHF !== false ? 'checked' : '') + '><span>HF video vaadu (first try)</span></div>' +
  '<h3>➕ Extra AI (any OpenAI-compatible, optional)</h3>' +
  '<div class="hint">Inko free AI key unte ikkada pettandi – limit aipothe automatic ga idi vaadutundi.</div>' +
  '<label>URL</label><input id="sXu" placeholder="https://.../v1/chat/completions" value="' + esc(S.xUrl) + '">' +
  '<label>Key</label><input id="sXk" type="password" autocomplete="off" value="' + esc(S.xKey) + '">' +
  '<label>Model</label><input id="sXm" value="' + esc(S.xModel) + '">' +
  '<h3>☁️ Puter – free account (no key)</h3>' +
  '<div class="hint">Real AI <b>videos</b>, AI chat backup, apps ki free <b>live hosting</b>. Free monthly credits (Puter isthundi). Google tho sign in cheyochu.</div>' +
  '<button class="btn" id="sPuter">' + (S.puterUser ? '✅ Connected: ' + esc(S.puterUser) : '🔗 Puter connect (free)') + '</button>' +
  '<div class="tog"><input type="checkbox" id="sPutOn" ' + (S.usePuter !== false ? 'checked' : '') + '><span>Puter vaadu (video, backup AI, hosting)</span></div>' +
  '<h3>🎨 Look & Voice</h3>' +
  '<div class="row"><div><label>Theme</label><select id="sTheme"><option value="dark">Dark</option><option value="light">Light</option></select></div>' +
  '<div><label>Mic language</label><select id="sLang"><option value="te-IN">Telugu (te-IN)</option><option value="en-IN">English (en-IN)</option></select></div></div>' +
  '<div class="tog"><input type="checkbox" id="sAutoUp" ' + (S.autoUpgrade !== false ? 'checked' : '') + '><span>🤖 Auto upgrade (test pass aithe confirm lekunda apply)</span></div>' +
  '<div class="tog"><input type="checkbox" id="sAutoFix" ' + (S.autoFix !== false ? 'checked' : '') + '><span>🩹 Auto solve (errors vasthe nene fix chesta)</span></div>' +
  '<div class="tog"><input type="checkbox" id="sWeb" ' + (S.autoWeb !== false ? 'checked' : '') + '><span>🌐 Auto web search (news/results/prices ki live info)</span></div>' +
  '<div class="tog"><input type="checkbox" id="sTts" ' + (S.tts ? 'checked' : '') + '><span>🔊 Replies ni gattiga chaduvu (TTS)</span></div>' +
  '<div class="tog"><input type="checkbox" id="sAuto" ' + (S.autoSendVoice ? 'checked' : '') + '><span>🎤 Mic aapagane auto-send</span></div>' +
  '<div class="tog"><input type="checkbox" id="sNotif"><span>🔔 Reminder notifications allow cheyyi</span></div>' +
  '<h3>🛠️ Self-improve (optional, GitHub)</h3>' +
  '<div class="hint">/upgrade command kosam. Fine-grained token: <b>only sai-agent repo</b>, Contents = Read and write. Vere repos ki access ivvakandi! <a href="https://github.com/settings/personal-access-tokens/new" target="_blank" rel="noopener">Token create</a></div>' +
  '<label>GitHub token</label><input id="sGhT" type="password" autocomplete="off" placeholder="github_pat_..." value="' + esc(S.ghToken) + '">' +
  '<div class="row"><div><label>Owner (username)</label><input id="sGhO" value="' + esc(S.ghOwner) + '"></div><div><label>Repo</label><input id="sGhR" value="' + esc(S.ghRepo) + '"></div><div><label>Branch</label><input id="sGhB" value="' + esc(S.ghBranch || 'main') + '"></div></div>' +
  '<h3>💾 Data</h3>' +
  '<button class="btn" id="sExp">⬇️ Export JSON</button><button class="btn" id="sImp">⬆️ Import JSON</button><input type="file" id="sFile" accept="application/json,.json" style="display:none">' +
  '<button class="btn bad" id="sWipe">🗑️ Chat clear</button>' +
  '<div style="margin-top:16px"><button class="btn pri" id="sSave">💾 Save</button><button class="btn" id="sTest">🧪 Test AI</button><button class="btn" data-close>Close</button></div>' +
  '<div class="hint" style="margin-top:10px">Version ' + esc(localStorage.getItem(K.ver) || '?') + (LKG_MODE ? ' (safe mode)' : '') + '</div>';
  openSheet(html, (p) => {
    $('#sTheme', p).value = S.theme; $('#sLang', p).value = S.voiceLang;
    $('#sNotif', p).checked = ('Notification' in window) && Notification.permission === 'granted';
    $('#sNotif', p).onchange = async (e) => {
      if (!e.target.checked) return;
      if (!('Notification' in window)) { toast('Notifications support ledu'); e.target.checked = false; return; }
      const r = await Notification.requestPermission(); e.target.checked = r === 'granted';
      toast(r === 'granted' ? '🔔 Notifications on!' : 'Permission ivvaledu');
    };
    const collect = () => {
      S.groqKey = $('#sGroq', p).value.trim(); S.geminiKey = $('#sGem', p).value.trim(); S.orKey = $('#sOr', p).value.trim();
      S.usePollinations = $('#sPol', p).checked;
      S.groqModels = $('#sGroqM', p).value.trim() || DEFAULT_SETTINGS.groqModels;
      S.geminiModel = $('#sGemM', p).value.trim() || DEFAULT_SETTINGS.geminiModel;
      S.orModel = $('#sOrM', p).value.trim() || DEFAULT_SETTINGS.orModel;
      S.theme = $('#sTheme', p).value; S.voiceLang = $('#sLang', p).value;
      S.autoWeb = $('#sWeb', p).checked; S.autoUpgrade = $('#sAutoUp', p).checked; S.autoFix = $('#sAutoFix', p).checked; S.tts = $('#sTts', p).checked; S.autoSendVoice = $('#sAuto', p).checked;
      S.ghToken = $('#sGhT', p).value.trim(); S.ghOwner = $('#sGhO', p).value.trim(); S.ghRepo = $('#sGhR', p).value.trim(); S.ghBranch = $('#sGhB', p).value.trim() || 'main';
      S.usePuter = $('#sPutOn', p).checked;
      S.gClientId = ($('#sGcid', p) || { value: '' }).value.trim(); S.useHF = $('#sHfOn', p).checked; S.hfToken = $('#sHf', p).value.trim(); S.hfSpace = ($('#sHfS', p).value.trim() === HF_SPACE_DEF) ? '' : $('#sHfS', p).value.trim();
      S.xUrl = $('#sXu', p).value.trim(); S.xKey = $('#sXk', p).value.trim(); S.xModel = $('#sXm', p).value.trim();
      S.setupDone = true;
      // new keys -> forget old "bad key" blocks
      Object.keys(provStats).forEach((k) => { if (k.endsWith('|*')) delete provStats[k]; else provStats[k].failUntil = 0; });
      saveProv(); saveSettings(); applyTheme(); updateDot();
    };
    loadPuter().catch(() => {});
    $('#sPuter', p).onclick = async (e) => { const b = e.target; b.textContent = '⏳ Puter sign-in…'; try { const u = await puterSignIn(); b.textContent = '✅ Connected: ' + (u || 'ok'); toast('☁️ Puter connect ayyindi!'); } catch (er) { b.textContent = '🔗 Puter connect (free)'; toast('❌ Puter: ' + ((er && er.message) || 'sign-in cancel')); } };
    $('#sSave', p).onclick = () => { collect(); closeSheet(); toast('✅ Save ayyindi'); if (!chat.length) renderChat(); };
    $('#sTest', p).onclick = async () => {
      collect(); const b = $('#sTest', p); b.textContent = '⏳ Testing…';
      try { const r = await callLLM([{ role: 'user', content: 'Reply with just: OK' }], null, null, { maxTokens: 50 }); b.textContent = '✅ ' + r.provider.name + ' pani chestondi'; }
      catch (e) { b.textContent = '❌ Fail – Health chudandi'; }
    };
    $('#sExp', p).onclick = exportData;
    $('#sImp', p).onclick = () => $('#sFile', p).click();
    $('#sFile', p).onchange = (e) => importData(e.target.files[0]);
    $('#sWipe', p).onclick = () => { if (confirm('Chat motham clear cheyyala?')) { chat = []; saveChat(); renderChat(); toast('Clear ayyindi'); } };
  });
}

/* ---- Memory ---- */
function openMemory() {
  const list = memory.map((m) => '<div class="li"><span class="tx">' + esc(m.text) + '</span><button class="x" data-id="' + m.id + '">🗑️</button></div>').join('') || '<p class="hint">Inka emi gurthu levu. Chat lo "naa peru…, naaku … ishtam" ani cheppu.</p>';
  openSheet(head('🧠 Memory (' + memory.length + ')') + '<div class="row"><input id="mNew" placeholder="Kotha fact add cheyyi…"><button class="btn pri" id="mAdd" style="flex:none">Add</button></div>' + list, (p) => {
    $('#mAdd', p).onclick = () => { const v = $('#mNew', p).value.trim(); if (!v) return; memory.push({ id: now(), text: v, t: now() }); saveMem(); openMemory(); };
    p.querySelectorAll('.x').forEach((b) => (b.onclick = () => { memory = memory.filter((m) => String(m.id) !== b.dataset.id); saveMem(); openMemory(); }));
  });
}

/* ---- To-dos ---- */
function openTodos() {
  const sorted = todos.slice().sort((a, b) => (a.done - b.done) || ((a.due || 9e15) - (b.due || 9e15)));
  const list = sorted.map((t) => '<div class="li ' + (t.done ? 'done' : '') + '"><input type="checkbox" data-id="' + t.id + '" ' + (t.done ? 'checked' : '') + '><span class="tx">' + esc(t.text) + (t.due ? '<br><span class="meta">⏰ ' + fmtTime(t.due) + (t.notified ? ' ✓' : '') + '</span>' : '') + '</span><button class="x" data-id="' + t.id + '">🗑️</button></div>').join('') || '<p class="hint">To-dos levu. Chat lo "repu 6pm ki … gurthu cheyyi" ani cheppu.</p>';
  openSheet(head('✅ To-dos & Reminders') +
    '<input id="tNew" placeholder="Em cheyyali?"><div class="row" style="margin-top:6px"><input id="tDue" type="datetime-local"><button class="btn pri" id="tAdd" style="flex:none">Add</button></div>' +
    '<div class="hint">Notifications kosam app open ga undali (leda background lo recent ga). Settings lo 🔔 allow cheyyandi.</div>' + list +
    (todos.some((t) => t.done) ? '<button class="btn" id="tClr">Done ainavi teeseyyi</button>' : ''), (p) => {
    $('#tAdd', p).onclick = () => {
      const v = $('#tNew', p).value.trim(); if (!v) return;
      const dv = $('#tDue', p).value; const due = dv ? new Date(dv).getTime() : null;
      todos.push({ id: now(), text: v, due: due && !isNaN(due) ? due : null, done: false, notified: false, t: now() }); saveTodos(); renderTodoBadge(); openTodos();
    };
    p.querySelectorAll('input[type=checkbox][data-id]').forEach((c) => (c.onchange = () => { const t = todos.find((x) => String(x.id) === c.dataset.id); if (t) { t.done = c.checked; saveTodos(); renderTodoBadge(); openTodos(); } }));
    p.querySelectorAll('.x').forEach((b) => (b.onclick = () => { todos = todos.filter((t) => String(t.id) !== b.dataset.id); saveTodos(); renderTodoBadge(); openTodos(); }));
    const c = $('#tClr', p); if (c) c.onclick = () => { todos = todos.filter((t) => !t.done); saveTodos(); openTodos(); };
  });
}

/* ---- Health ---- */
function openHealth() {
  const ps = providers();
  const rows = ps.map((p) => {
    const st = stat(p); const sc = healthScore(st); const down = providerDown(p);
    const cls = down ? 'bad' : sc == null ? '' : sc >= 70 ? 'ok' : 'warn';
    return '<div class="prov"><span class="dot ' + cls + '"></span><b>' + esc(p.name) + '<br><span class="meta">' + esc(p.model) + '</span></b><span class="meta" style="text-align:right">' +
      (sc == null ? 'inka test kaaledu' : 'score ' + sc + '% · ' + st.ok + '✓ ' + st.fail + '✗') + (st.lastMs ? '<br>' + st.lastMs + 'ms' : '') +
      (down ? '<br>⏸️ ' + Math.ceil((Math.max(st.failUntil, (provStats[p.id + '|*'] || {}).failUntil || 0) - now()) / 60000) + ' min skip' : '') + '</span></div>';
  }).join('') || '<p class="hint">Providers levu – Settings lo key pettandi.</p>';
  const log = healthLog.slice(-40).reverse().map((h) => new Date(h.t).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' }) + ' [' + h.level + '] ' + h.msg).join('\n') || 'Errors levu 🎉';
  const sw = navigator.serviceWorker && navigator.serviceWorker.controller ? '✅ active' : '⚠️ ledu (first load lo normal)';
  openSheet(head('🩺 Health') +
    '<div class="hint">Version: <b>' + esc(localStorage.getItem(K.ver) || '?') + '</b> · Service worker: ' + sw + (LKG_MODE ? ' · <b>SAFE MODE</b>' : '') + ' · ' + (navigator.onLine ? '🌐 online' : '📴 offline') + '</div>' +
    '<h3>AI providers</h3>' + rows +
    '<h3>Recent errors</h3><div class="log">' + esc(log) + '</div>' +
    '<div style="margin-top:12px"><button class="btn pri" id="hFix">🔧 Fix it</button><button class="btn" id="hUpd">🔄 Update check</button><button class="btn" id="hReset">↺ Provider skips reset</button><button class="btn" id="hClr">Log clear</button></div>' +
    '<div class="hint">Fix it = caches clear + service worker re-register + reload. Mee chat/keys/memory safe ga untayi.</div>', (p) => {
    $('#hFix', p).onclick = fixIt;
    $('#hUpd', p).onclick = async () => { const r = await checkUpdate(true); toast(r === 'same' ? '👍 Latest version ne undi' : r === 'updated' ? 'Update avthondi…' : 'Update check fail (offline?)'); };
    $('#hReset', p).onclick = () => { provStats = {}; saveProv(); updateDot(); openHealth(); toast('Reset ayyindi'); };
    $('#hClr', p).onclick = () => { healthLog = []; store.set(K.health, []); openHealth(); };
  });
}
async function fixIt() {
  toast('🔧 Fixing…', 4000);
  logHealth('info', 'Fix it run chesaru');
  try {
    localStorage.setItem('sai_boot_fails', '0');
    if (window.caches) { const ks = await caches.keys(); for (const k of ks) if (k !== 'sai-lkg') await caches.delete(k); }
    if (navigator.serviceWorker) {
      const rs = await navigator.serviceWorker.getRegistrations();
      for (const r of rs) await r.unregister();
      await navigator.serviceWorker.register('sw.js');
    }
  } catch (e) { logHealth('error', 'Fix it: ' + e.message); }
  setTimeout(() => location.reload(), 600);
}

function updateDot() {
  const el = $('#pdot'); if (!el) return;
  const ps = providers();
  const up = ps.filter((p) => !providerDown(p));
  el.className = 'dot ' + (!ps.length ? 'bad' : !up.length ? 'bad' : up.length < ps.length ? 'warn' : 'ok');
  el.title = up.length + '/' + ps.length + ' AI providers ready';
}

/* ================= Export / import ================= */
function exportData() {
  const data = { app: 'sai-agent', exported: new Date().toISOString(), version: localStorage.getItem(K.ver), settings: S, chat, memory, todos, upgrades };
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob);
  a.download = 'sai-agent-backup-' + new Date().toISOString().slice(0, 10) + '.json';
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  toast('⬇️ Backup download ayyindi (keys kuda unnayi – jagratha!)', 4000);
}
function importData(file) {
  if (!file) return;
  const fr = new FileReader();
  fr.onload = () => {
    try {
      const d = JSON.parse(fr.result);
      if (!d || d.app !== 'sai-agent') throw new Error('Idi Sai Agent backup kaadu');
      if (!confirm('Import chesthe ippati data replace avthundi. OK?')) return;
      if (d.settings) { S = Object.assign({}, DEFAULT_SETTINGS, d.settings); saveSettings(); }
      if (Array.isArray(d.chat)) chat = d.chat;
      if (Array.isArray(d.memory)) memory = d.memory;
      if (Array.isArray(d.todos)) todos = d.todos;
      if (Array.isArray(d.upgrades)) upgrades = d.upgrades;
      validateState(); saveChat(); saveMem(); saveTodos(); store.set(K.upg, upgrades);
      closeSheet(); renderAll(); toast('⬆️ Import ayyindi');
    } catch (e) { toast('Import fail: ' + e.message, 4000); }
  };
  fr.readAsText(file);
}

/* ================= Self-update (version.json) ================= */
async function saveLKG(src, ver) {
  if (!src || !window.caches) return;
  try {
    const c = await caches.open('sai-lkg');
    await c.put('app.js', new Response(src, { headers: { 'Content-Type': 'application/javascript', 'X-Sai-Version': ver || '' } }));
  } catch (e) { logHealth('warn', 'LKG save fail: ' + e.message); }
}
let updating = false;
async function checkUpdate(manual) {
  if (PREVIEW || updating) return 'skip';
  try {
    const r = await fetch('version.json?t=' + now(), { cache: 'no-store' });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    const remote = String((await r.json()).version || '').trim();
    if (!remote) throw new Error('version empty');
    localStorage.setItem('sai_last_check', String(now()));
    const local = localStorage.getItem(K.ver);
    if (!local) { localStorage.setItem(K.ver, remote); showVer(); return 'same'; }
    if (local === remote) return 'same';
    // ---- new version ----
    updating = true;
    logHealth('info', 'Kotha version ' + remote + ' (paathadi ' + local + ')');
    const nr = await fetch('app.js?v=' + encodeURIComponent(remote) + '&t=' + now(), { cache: 'no-store' });
    if (!nr.ok) throw new Error('app.js HTTP ' + nr.status);
    const newSrc = await nr.text();
    try { new Function(newSrc); } catch (e) { logHealth('error', 'Kotha app.js lo syntax error – update skip: ' + e.message); updating = false; return 'bad'; }
    // old running code becomes last-known-good (only if it is not already the LKG copy)
    if (!LKG_MODE) await saveLKG(window.__APP_SRC, local);
    if (window.caches) {
      const c = await caches.open('sai-app-v1');
      await c.put(new URL('app.js', location.href).href, new Response(newSrc, { headers: { 'Content-Type': 'application/javascript' } }));
    }
    try { const reg = navigator.serviceWorker && (await navigator.serviceWorker.getRegistration()); if (reg) await reg.update(); } catch (_) {}
    localStorage.setItem(K.ver, remote);
    localStorage.setItem('sai_boot_fails', '0');
    localStorage.setItem('sai_just_updated', remote);
    const go = () => { if (busy) { setTimeout(go, 2000); return; } location.reload(); };
    toast('⬇️ Kotha version ' + remote + ' download ayyindi…', 2000);
    setTimeout(go, 1500);
    return 'updated';
  } catch (e) {
    updating = false;
    if (manual) logHealth('warn', 'Update check: ' + e.message);
    return 'fail';
  }
}
function showVer() { const v = $('#ver'); if (v) v.textContent = 'v' + (localStorage.getItem(K.ver) || '') + (LKG_MODE ? ' (safe)' : '') + (PREVIEW ? ' (preview)' : ''); }

/* ================= Self-improve via GitHub ================= */
function b64ToUtf8(b64) { const bin = atob(b64.replace(/\s/g, '')); const bytes = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i); return new TextDecoder().decode(bytes); }
function utf8ToB64(str) { const bytes = new TextEncoder().encode(str); let bin = ''; for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000)); return btoa(bin); }
function ghReady() { return S.ghToken && S.ghOwner && S.ghRepo; }
async function gh(path, opts) {
  opts = opts || {};
  const r = await fetch('https://api.github.com/repos/' + encodeURIComponent(S.ghOwner) + '/' + encodeURIComponent(S.ghRepo) + path, {
    method: opts.method || 'GET',
    headers: { Authorization: 'Bearer ' + S.ghToken, Accept: 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28', ...(opts.body ? { 'Content-Type': 'application/json' } : {}) },
    body: opts.body ? JSON.stringify(opts.body) : undefined,
    cache: 'no-store'
  });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error('GitHub ' + r.status + ': ' + (j.message || r.statusText));
  return j;
}
async function ghGetFile(name, ref) {
  const j = await gh('/contents/' + name + '?ref=' + encodeURIComponent(ref || S.ghBranch || 'main'));
  let text;
  if (j.content) text = b64ToUtf8(j.content);
  else if (j.download_url) text = await (await fetch(j.download_url, { cache: 'no-store' })).text(); // files > 1MB
  else if (j.git_url) { const bl = await gh('/git/blobs/' + j.sha); text = b64ToUtf8(bl.content); }
  return { text, sha: j.sha };
}
async function ghPutFile(name, text, sha, message, branch) {
  return gh('/contents/' + name, { method: 'PUT', body: { message, content: utf8ToB64(text), sha, branch: branch || S.ghBranch || 'main' } });
}
function bumpVersion(v) { const p = String(v || '1.0.0').split('.').map((x) => parseInt(x, 10) || 0); while (p.length < 3) p.push(0); p[2]++; return p.join('.'); }

/* Apply SEARCH/REPLACE blocks returned by the LLM */
function applyEdits(src, reply) {
  const re = /<<<<<<< SEARCH\n([\s\S]*?)\n=======\n([\s\S]*?)\n>>>>>>> REPLACE/g;
  let m, out = src, count = 0; const hunks = [];
  while ((m = re.exec(reply))) {
    const find = m[1], rep = m[2];
    let idx = out.indexOf(find);
    if (idx === -1) {
      // tolerate trailing-space / CRLF differences
      const norm = (s) => s.replace(/[ \t]+$/gm, '');
      const nOut = norm(out), nFind = norm(find);
      if (nOut.indexOf(nFind) === -1) throw new Error('Edit #' + (count + 1) + ' SEARCH text file lo dorakaledu:\n' + find.slice(0, 160));
      out = nOut; idx = out.indexOf(nFind);
      out = out.slice(0, idx) + rep + out.slice(idx + nFind.length);
    } else {
      if (out.indexOf(find, idx + 1) !== -1) throw new Error('Edit #' + (count + 1) + ' SEARCH text rendu chotla undi – confusing');
      out = out.slice(0, idx) + rep + out.slice(idx + find.length);
    }
    hunks.push({ find, rep }); count++;
  }
  return { out, count, hunks };
}
function simpleDiff(a, b) {
  const A = a.split('\n'), B = b.split('\n');
  let s = 0; while (s < A.length && s < B.length && A[s] === B[s]) s++;
  let ea = A.length - 1, eb = B.length - 1; while (ea >= s && eb >= s && A[ea] === B[eb]) { ea--; eb--; }
  return { start: s + 1, removed: A.slice(s, ea + 1), added: B.slice(s, eb + 1) };
}
function diffHtml(hunks) {
  return hunks.map((h, i) => '<span class="h">@@ change ' + (i + 1) + (h.line ? ' (line ~' + h.line + ')' : '') + '</span>\n' +
    h.find.split('\n').map((l) => '<span class="d">- ' + esc(l) + '</span>').join('\n') + '\n' +
    h.rep.split('\n').map((l) => '<span class="a">+ ' + esc(l) + '</span>').join('\n')).join('\n\n');
}


/* ================= Plugins: safe self-upgrade =================
   New features are small files in plugins/ (listed in plugins.json). The core app.js is never touched,
   so a bad feature can never break the app: it is caught, switched off and fixed. */
const PLUG = { cmds: {}, hooks: { reply: [], send: [], bubble: [] }, loaded: {}, list: [] };
function plugApi(name) {
  const ns = 'sai_p_' + name + '_';
  return {
    name, version: () => (store.get('sai_ver', '') || ''),
    addCommand: (c, desc, fn) => { c = '/' + String(c).replace(/^\//, '').toLowerCase(); PLUG.cmds[c] = { fn, desc: desc || '', plugin: name }; },
    addCSS: (css) => { const st = document.createElement('style'); st.dataset.plugin = name; st.textContent = css; document.head.appendChild(st); return st; },
    addHeaderButton: (icon, title, fn) => { const b = document.createElement('button'); b.className = 'ib'; b.title = title || ''; b.textContent = icon; b.dataset.plugin = name; b.onclick = fn; const h = document.querySelector('header'); const set = h && h.querySelector('#btnSet, [title*="Settings"], .ib:last-child'); if (h) h.insertBefore(b, set || null); return b; },
    addKnowledge: (key, text) => { (window.__saKnow = window.__saKnow || {})[String(key)] = String(text).slice(0, 6000); },
    say: (t) => addSys(String(t)), toast: (t) => toast(String(t)),
    ask: async (prompt, system) => { const r = await callLLM([{ role: 'system', content: system || 'You are a helpful assistant. Reply in simple Tenglish.' }, { role: 'user', content: String(prompt) }], null, null, { timeoutMs: 60000 }); return stripThink(r.text); },
    get: (k, d) => store.get(ns + k, d), set: (k, v) => store.set(ns + k, v),
    onReply: (fn) => PLUG.hooks.reply.push(fn), onSend: (fn) => PLUG.hooks.send.push(fn),
    onMessage: (fn) => { PLUG.hooks.bubble.push(fn); document.querySelectorAll('#msgs .msg').forEach((el) => { if (el._m) { try { fn(el, el._m); } catch (_) {} } }); },
    messages: () => chat, saveChat: () => saveChat(), rerender: () => renderChat(), input: () => $('#inp'), send: (t) => send(t),
    sheet: (title, html, onMount) => openSheet(head(esc(title)) + html, onMount),
    md: (t) => md(t), esc: (t) => esc(t), $: (q) => document.querySelector(q), $$: (q) => Array.from(document.querySelectorAll(q)),
    permission: async (kind) => { try { if (kind === 'notifications') return (await Notification.requestPermission()) === 'granted'; if (kind === 'location') return await new Promise((ok) => navigator.geolocation.getCurrentPosition(() => ok(true), () => ok(false))); if (kind === 'mic' || kind === 'camera') { const st = await navigator.mediaDevices.getUserMedia(kind === 'mic' ? { audio: true } : { video: true }); st.getTracks().forEach((t) => t.stop()); return true; } } catch (_) {} return false; },
    // owner-only, limited GitHub access for the YouTube Robot: creator stories, video scripts, start the robot
    github: async (path, opts) => {
      if (!ghReady()) throw new Error('GitHub token ledu – ☰ → Settings lo GitHub token pettandi');
      if (!/^\/contents\/(stories|scripts|thumbs)(\/[\w.-]+)?(\?ref=state)?$/.test(path) && path !== '/actions/workflows/youtube-auto.yml/dispatches') throw new Error('Ee GitHub path ki permission ledu');
      return gh(path, opts);
    },
    image: (prompt) => imgUrl(prompt), settings: () => Object.assign({}, S, { ghToken: undefined, groqKey: undefined, geminiKey: undefined })
  };
}
const PLUG_DOC = `Plugin API (object SA is passed in; plain browser JS, no imports, no libraries):
SA.addCommand(name, desc, async (argText) => {...})  // chat command like /name
SA.addCSS(cssText)                                    // add styles (theme vars: --bg --bg2 --fg --mut --bd --acc)
SA.addHeaderButton(emoji, title, onClick)             // small button in top bar
SA.addKnowledge(key, text)  // facts the chat AI uses to answer doubts
SA.github(path, opts)  // owner only: /contents/stories|scripts|thumbs/... on state branch, workflow dispatch
SA.say(markdownText)  SA.toast(text)                  // show message in chat / small popup
SA.ask(prompt, systemOptional) -> Promise<string>      // ask the AI (free chain)
SA.get(key, default)  SA.set(key, value)              // save data on phone (per plugin)
SA.onReply(fn(text))  SA.onSend(fn(text))             // hooks after AI reply / when user sends
SA.sheet(title, html, onMount(panelEl))               // open a bottom sheet with your html
SA.image(prompt) -> image url  SA.md(text) SA.esc(text) SA.$(css) SA.$$(css) SA.settings()
SA.permission('notifications'|'location'|'mic'|'camera') -> Promise<bool>  // ask the phone for access when the feature needs it
SA.onMessage(fn(el, msg))                             // runs for EVERY chat bubble (old and new). msg = {role:'user'|'assistant'|'sys', content, t}
SA.messages() -> chat array (live)  SA.saveChat()  SA.rerender()  SA.input() -> textarea  SA.send(text)
REAL APP MAP (use these exact selectors, never guess others): header = top bar; #msgs = chat list; each bubble is div.msg with class user / bot / sys and el._m = its message object; #inp = text box; #send = send button; #composer = bottom bar.
BUILT IN ALREADY (do not rebuild): tap a message -> Copy / Translate / Edit / Delete bar; code block copy/run buttons; theme; settings; health.
Use fetch() for free no-key public APIs (CORS-enabled). Never ask for or store passwords.`;
function runPlugin(p, code) {
  const fn = new Function('SA', '"use strict";\n' + code + '\n//# sourceURL=plugin-' + p.name + '.js');
  fn(plugApi(p.name));
  PLUG.loaded[p.name] = true;
}
async function loadPlugins() {
  if (/preview=1/.test(location.search)) return;
  let list = [];
  try { if (isDev()) { const r = await fetch('plugins-dev.json?t=' + now(), { cache: 'no-store' }); if (r.ok) list = await r.json(); } } catch (_) {}
  if (!Array.isArray(list) || !list.length) { try { list = await (await fetch('plugins.json?t=' + now(), { cache: 'no-store' })).json(); } catch (_) { return; } }
  if (!Array.isArray(list)) return;
  // just-made features show at once even before GitHub Pages finishes deploying (~1 min)
  const pc = store.get('sai_plugcache', {});
  Object.keys(pc).forEach((n) => { const e = list.find((p) => p.name === n); if ((!e && now() - pc[n].t < 900000) || (e && e.ver !== pc[n].ver && now() - pc[n].t < 900000)) { if (e) list.splice(list.indexOf(e), 1); list.push({ name: n, file: n + '.js', desc: pc[n].desc, use: pc[n].use, ver: pc[n].ver, on: true, _code: pc[n].code }); } });
  PLUG.list = list; const bad = store.get('sai_plugin_bad', {});
  for (const p of list) {
    if (!p || p.on === false || bad[p.name + '@' + p.ver]) continue;
    try { const code = p._code || await (await fetch('plugins/' + p.file + '?v=' + encodeURIComponent(p.ver || ''), { cache: 'no-store' })).text(); runPlugin(p, code); }
    catch (e) { bad[p.name + '@' + p.ver] = 1; store.set('sai_plugin_bad', bad); logHealth('error', 'plugin ' + p.name + ': ' + e.message); addSys('⚠️ Feature "' + p.name + '" lo error – off chesa. ' + (S.autoFix !== false && ghReady() ? 'Nene fix chestunna…' : '')); if (S.autoFix !== false && ghReady()) setTimeout(() => upgrade('Fix plugin ' + p.name + ' error: ' + e.message, { retry: true, fixPlugin: p.name }), 3000); }
  }
}
function slugify(t) { return String(t || 'feature').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 30) || 'feature'; }
async function upgradePlugin(what, auto) {
  addSys('🛠️ Kotha feature: "' + what.split('\n')[0] + '" – tayaru chestunna…');
  setBusy(true); curAbort = new AbortController();
  try {
    let list = []; let listSha;
    try { const f = await ghGetFile('plugins-dev.json'); list = JSON.parse(f.text || '[]'); listSha = f.sha; } catch (e) { if (!/404/.test(e.message)) throw e; try { list = JSON.parse((await ghGetFile('plugins.json')).text || '[]'); } catch (_) {} }
    // updating an existing plugin?
    let target = (auto && auto.fixPlugin) ? list.find((p) => p.name === auto.fixPlugin) : null;
    if (!target) { const low = what.toLowerCase(); target = list.find((p) => low.indexOf(p.name.replace(/-/g, ' ')) > -1 || low.indexOf(p.name) > -1) || null; }
    let oldCode = '', oldSha;
    if (target) { try { const f = await ghGetFile('plugins/' + target.file); oldCode = f.text; oldSha = f.sha; } catch (_) {} }
    const existing = list.map((p) => '- ' + p.name + ': ' + (p.desc || '')).join('\n') || '(none)';
    const sys = 'You write ONE small plugin for "Sai Agent", a mobile chat PWA (dark UI, Telugu-English users). ' + PLUG_DOC +
      '\nRules: the code runs once at app start with SA in scope; register commands/buttons/css/hooks; wrap async work in try/catch and show friendly Tenglish errors with SA.say; keep it under 250 lines; must work on Android Chrome; no external scripts; no top-level await; no import/export. ' +
      '\nBUILD EXACTLY WHAT THE USER ASKED, NOTHING EXTRA: no extra buttons, no extra header icons, no extra commands, no toasts or chat messages they did not ask for. Put UI exactly where they said (e.g. "on the message" = on that bubble, not the top bar). ' +
      '\nTHINK FIRST about the user\'s REAL goal (e.g. "stop a popup" means the popup must never appear, NOT show a message about it). Do not add toasts/chat messages that only claim something is done. ' +
      'If an existing plugin already tries the same thing, use THAT plugin\'s NAME (it will be replaced) instead of making a duplicate; if the user says it still does not work, that approach failed, so use a different real fix. ' +
      'A plugin runs AFTER the page loads, so it CANNOT change things the browser decides at load time (Chrome translate popup, page language, app icon/name, install banner, service worker), and it cannot control the phone outside the browser. For those, output only:\nCANNOT: short honest reason (Tenglish)\n' +
      'Otherwise output EXACTLY this format and nothing else:\nNAME: short-kebab-name\nDESC: one line what it does (Tenglish)\nUSE: one line how the user uses it (Tenglish, e.g. "/calc 5*8" or "top lo 🌙 button")\nVERIFY: one JS expression (single line) that returns true only if the feature is really in place right after the code ran, e.g. !!document.querySelector(\'#myBtn\') or !!document.querySelector(\'style[data-plugin]\')\n```js\n<plugin code>\n```';
    const user = 'USER WANTS: ' + what + '\n\nExisting plugins:\n' + existing + (oldCode ? '\n\nUPDATE this plugin (' + target.name + '), current code:\n```js\n' + oldCode + '\n```' : '');
    const att = (auto && auto.attempt) || 1;
    const prefs = [null, S.geminiKey ? 'gemini' : 'openrouter', S.groqKey ? 'groq' : null, null, null];
    const res = await callLLM([{ role: 'system', content: sys }, { role: 'user', content: user }], null, curAbort.signal, { timeoutMs: 90000, temperature: 0.2, maxTokens: 6000, prefer: prefs[att - 1] || null });
    const out = stripThink(res.text);
    const cannot = (out.match(/^CANNOT:\s*(.+)/m) || [])[1];
    if (cannot && !/```/.test(out)) { logHealth('warn', 'plugin cannot: ' + cannot); setBusy(false); return await upgrade(what, { core: true, quiet: true, retry: (auto && auto.retry) }); }
    const code = (out.match(/```(?:js|javascript)?\s*\n([\s\S]*?)```/) || [])[1];
    if (!code || code.length < 30) throw new Error('AI code ivvaledu');
    const name = target ? target.name : slugify((out.match(/NAME:\s*(.+)/) || [])[1] || what);
    const desc = ((out.match(/DESC:\s*(.+)/) || [])[1] || what).trim().slice(0, 140);
    const use = ((out.match(/USE:\s*(.+)/) || [])[1] || '').trim().slice(0, 140);
    const verify = ((out.match(/^VERIFY:\s*(.+)$/m) || [])[1] || '').trim();
    if (!target) { const ex = list.find((p) => p.name === name); if (ex) { target = ex; try { const f = await ghGetFile('plugins/' + ex.file); oldSha = f.sha; } catch (_) {} } }
    try { new Function('SA', code); } catch (e) { throw new Error('Code lo syntax error: ' + e.message); }
    // live test right here, before saving: if it throws, nothing is saved
    const before = { cmds: Object.assign({}, PLUG.cmds), r: PLUG.hooks.reply.length, s: PLUG.hooks.send.length };
    document.querySelectorAll('[data-plugin="' + name + '"]').forEach((el) => el.remove());
    Object.keys(PLUG.cmds).forEach((c) => { if (PLUG.cmds[c].plugin === name) delete PLUG.cmds[c]; });
    try { runPlugin({ name }, code); } catch (e) { PLUG.cmds = before.cmds; document.querySelectorAll('[data-plugin="' + name + '"]').forEach((el) => el.remove()); throw new Error('Test lo error: ' + e.message); }
    let verified = false;
    if (verify) { let vr = false; try { await sleep(400); vr = !!(new Function('return (' + verify + ');'))(); } catch (e) { vr = false; } if (!vr) { document.querySelectorAll('[data-plugin="' + name + '"]').forEach((el) => el.remove()); throw new Error('Check fail – code run ayyindi kani feature nijanga pani cheyyatledu (' + verify.slice(0, 80) + ')'); } verified = true; }
    const file = name + '.js'; const ver = String(now());
    const msg = 'Sai Agent auto-upgrade: ' + (target ? 'update ' : 'add ') + name;
    await ghPutFile('plugins/' + file, code, oldSha, msg);
    { const pc = store.get('sai_plugcache', {}); pc[name] = { code, ver, desc, use, t: now() }; store.set('sai_plugcache', pc); }
    const entry = { name, file, desc, use, ver, on: true, t: new Date().toISOString() };
    const i = list.findIndex((p) => p.name === name); if (i > -1) list[i] = entry; else list.push(entry);
    await ghPutFile('plugins-dev.json', JSON.stringify(list, null, 2) + '\n', listSha, msg + ' (test list)');
    const bad = store.get('sai_plugin_bad', {}); Object.keys(bad).forEach((k) => { if (k.indexOf(name + '@') === 0) delete bad[k]; }); store.set('sai_plugin_bad', bad);
    upgrades.push({ t: now(), msg, plugin: name, version: ver }); store.set(K.upg, upgrades.slice(-20));
    addSys((verified ? '🎉 **Ready: ' : '🧪 **Try cheyyandi: ') + name + '** (' + (target ? 'update' : 'kotha feature') + ', via ' + res.provider.name + ')\n' + desc + (use ? '\n👉 Ela vadali: ' + use : '') + (verified ? '\n✔️ Phone lo check chesa – feature load ayyindi.' : '\n⚠️ Auto-check cheyyalekapoyanu.') + '\nMeeru okasari chusi cheppandi – pani cheyyakapothe "' + name + ' pani cheyyatledu" ani cheppandi, vere vidhanga chesta. Bagunte ☰ → 🚀 **Publish**. Vaddu ante `/plugin off ' + name + '`.');
  } catch (e) {
    if (e.name === 'AbortError' && curAbort.signal.aborted && !(e.message || '').startsWith('Timeout')) addSys('⏹ Upgrade aapesam (stop nokkaru).');
    else if (((auto && auto.attempt) || 1) < 5) {
      const n = ((auto && auto.attempt) || 1) + 1;
      const hint = n >= 4 ? ' Make the SIMPLEST small working version (a /command that does the core job), even if not all parts are possible.' : ' Try a different, simpler approach.';
      setBusy(false); addSys('🔁 Try ' + (n - 1) + ' fail (' + String(e.message).slice(0, 80) + ') – vere AI / vere vidhanam tho try ' + n + '/5…');
      await sleep(1500);
      return upgradePlugin(what.split('\n(Previous')[0] + '\n(Previous attempt failed: ' + String(e.message).slice(0, 200) + '.' + hint + ')', Object.assign({}, auto || {}, { attempt: n }));
    }
    else addSys('❌ 5 sarlu vere vere AI lato try chesina add avvaledu: ' + e.message + '\nIdi browser lo kudaradu anukunta (phone control, calls laantivi). Konchem vere ga cheppandi.');
    logHealth('warn', 'plugin upgrade: ' + e.message);
  } finally { setBusy(false); }
}
async function pluginCmd(arg) {
  const [sub, name] = arg.split(/\s+/);
  if (!sub || sub === 'list') {
    const list = PLUG.list.length ? PLUG.list : await fetch('plugins.json?t=' + now()).then((r) => r.json()).catch(() => []);
    addSys(list.length ? '🧩 **Features (' + list.length + ')**\n' + list.map((p) => (p.on === false ? '⏸️ ' : '✅ ') + '**' + p.name + '** – ' + (p.desc || '') + (p.use ? ' (' + p.use + ')' : '')).join('\n') + '\n\n`/plugin off name` · `/plugin on name` · `/plugin del name`' : 'Inka extra features levu. Cheppandi: "nee lo calculator add cheyyi".');
    return;
  }
  if (!ghReady()) { addSys('Settings lo GitHub token pettandi.'); return; }
  let f; try { f = await ghGetFile('plugins-dev.json'); } catch (_) { f = { text: (await ghGetFile('plugins.json')).text, sha: undefined }; } const list = JSON.parse(f.text || '[]'); const p = list.find((x) => x.name === name);
  if (!p) { addSys('"' + (name || '') + '" ane feature ledu. `/plugin list` chudandi.'); return; }
  if (sub === 'del') { const pf = await ghGetFile('plugins/' + p.file).catch(() => null); if (pf) await gh('/contents/plugins/' + p.file, { method: 'DELETE', body: { message: 'remove plugin ' + name, sha: pf.sha, branch: S.ghBranch || 'main' } }); list.splice(list.indexOf(p), 1); }
  else p.on = sub !== 'off';
  await ghPutFile('plugins-dev.json', JSON.stringify(list, null, 2) + '\n', f.sha, 'plugin ' + sub + ' ' + name);
  addSys('✅ ' + name + ' ' + (sub === 'del' ? 'delete chesa' : sub === 'off' ? 'off chesa' : 'on chesa') + ' (test lo). Reload aithe meeku apply; andariki kavali ante ☰ → 🚀 Publish.');
}

/* ================= Auto upgrade / auto solve ================= */
// Tests the new code in a hidden copy of the app; applies only if it boots. Then the app reloads itself with the change.
function bootTest(src) {
  return new Promise((resolve) => {
    try { localStorage.setItem('sai_preview_src', src); } catch (e) { return resolve(false); }
    const f = document.createElement('iframe'); f.style.cssText = 'position:fixed;left:-9999px;width:360px;height:640px;opacity:0';
    let done = false; const fin = (ok) => { if (done) return; done = true; clearInterval(iv); clearTimeout(to); f.remove(); resolve(ok); };
    const iv = setInterval(() => { try { if (f.contentWindow && f.contentWindow.__SAI_BOOTED === true) fin(true); } catch (_) {} }, 400);
    const to = setTimeout(() => fin(false), 12000);
    f.src = 'index.html?preview=1&t=' + now(); document.body.appendChild(f);
  });
}
async function autoApply(what, auto) {
  if (!pending) return;
  setStatus && setStatus('🧪 Kotha version test chestunna…');
  addSys('🧪 Kotha code ni phone lo hidden ga test chestunna…');
  const ok = await bootTest(pending.newSrc);
  if (!ok) {
    pending = null;
    if (auto && auto.heal) return healNext(auto.heal, 'hidden boot test lo boot avvaledu');
    if (!auto || auto.retry !== false) { addSys('⚠️ Test lo boot avvaledu – apply cheyyaledu. Inko vidhanga malli try chestunna…'); return upgrade(what + '\n(Previous attempt did not boot. Make a smaller, safer change.)', { retry: false }); }
    addSys('❌ Auto-upgrade: test pass avvaledu, kabatti old version ne unchanu (safe). Vere words lo cheppandi.'); return;
  }
  store.set('sai_after_upgrade', { what: String(what).split('\n')[0].slice(0, 160), ver: pending.newVer, t: now() });
  addSys('✅ Test pass. Apply chesi app ni update chestunna…');
  const hv = pending.newVer, hvia = pending.via;
  await applyPending(null);
  if (auto && auto.heal) {
    const up = upgrades[upgrades.length - 1] || {};
    if (up.version === hv) {
      store.set('sai_heal_check', { ver: hv, prevCommit: up.prevCommit, t: now() });
      auto.heal.steps.push([true, 'Try ' + auto.heal.i + ' (' + (hvia || auto.heal.cur) + '): syntax ✔ hidden boot test ✔ → test v' + hv + ' lo save']);
    } else auto.heal.steps.push([false, 'Try ' + auto.heal.i + ': save avvaledu']);
    report('Auto-solve: ' + auto.heal.key.slice(0, 60), auto.heal.steps);
  }
  // poll until the new version is live, then reload to show the result
  const want = store.get('sai_after_upgrade', {}).ver;
  for (let i = 0; i < 30; i++) {
    await sleep(15000);
    try { const v = (await (await fetch('dev.json?t=' + now(), { cache: 'no-store' }).then((r) => (r.ok ? r : fetch('version.json?t=' + now(), { cache: 'no-store' })))).json()).version; if (v === want) { addSys('🔄 Test v' + want + ' ready – reload chestunna…'); await sleep(1500); location.reload(); return; } } catch (_) {}
  }
}
function showAfterUpgrade() {
  const a = store.get('sai_after_upgrade', null); if (!a) return;
  store.set('sai_after_upgrade', null);
  if (now() - (a.t || 0) > 3600000) return;
  addSys('🎉 **Auto-upgrade done → v' + a.ver + '**\n"' + a.what + '" add/fix chesa. Try cheyyandi! Nachakapothe `/rollback`.');
}
// auto-solve: a real code error -> up to 3 fix tries (different free AI + different approach each time, once per error per day).
// Every candidate: syntax check + hidden boot test before it is saved (test build); after reload it is checked again and rolled back if it broke boot.
const HEAL_WAYS = ['Fix the root cause with the smallest possible change.',
  'The previous fix failed. Make the smallest safe change: add a null/undefined check or try/catch exactly where the error happens.',
  'Two fixes failed. Only wrap the failing code in try { } catch (e) { logHealth(\'warn\', e.message) } so the app keeps working; change nothing else.'];
function autoFixError(msg) {
  if (S.autoFix === false || !ghReady() || busy || /preview=1/.test(location.search)) return;
  if (/Script error|ResizeObserver|AbortError|network|Failed to fetch|Load failed|puter|extension/i.test(msg)) return;
  const seen = store.get('sai_autofix_seen', {}); const key = msg.slice(0, 120);
  if (seen[key] && now() - seen[key] < 86400000) return;
  seen[key] = now(); store.set('sai_autofix_seen', seen);
  setTimeout(() => { if (!busy) { addSys('🩹 Auto-solve: error dorikindi → "' + key + '". Nene fix chestunna (3 vidhaluga try chesta)…'); healNext({ msg, key, i: 0, steps: [], plan: healPlan() }); } }, 4000);
}
function healPlan() {
  const ids = []; ['gemini', 'groq', 'openrouter', 'extra', 'puter', 'pollinations'].forEach((id) => { if (providers().some((p) => p.id === id) && ids.indexOf(id) === -1) ids.push(id); });
  const plan = ids.slice(0, 3); while (plan.length && plan.length < 3) plan.push(plan[plan.length - 1]);
  return plan.length ? plan : [null];
}
function healNext(h, why) {
  if (why) { h.last = String(why).slice(0, 200); h.steps.push([false, 'Try ' + h.i + ' (' + (h.cur || 'AI') + '): ' + h.last.slice(0, 110)]); }
  if (h.i >= h.plan.length || h.i >= HEAL_WAYS.length) { h.steps.push([false, 'Fix dorakaledu – paatha working version ne undi (safe). Health 🩺 lo error chudandi.']); report('Auto-solve: ' + h.key.slice(0, 60), h.steps); logHealth('warn', 'auto-solve gave up: ' + h.key); return; }
  const id = h.plan[h.i]; h.cur = id || 'AI'; const way = HEAL_WAYS[h.i]; h.i++;
  if (h.i > 1) addSys('🔁 Auto-solve try ' + h.i + '/' + h.plan.length + ' – ' + h.cur + ' tho, inko vidhanga…');
  return upgrade('Fix this runtime error in app.js without removing features: ' + h.msg + '\n' + way + (h.last ? '\n(Previous attempt failed: ' + h.last + ')' : ''), { retry: false, core: true, quiet: h.i > 1, prefer: id, heal: h });
}
// after a reload: did the auto-solve test build boot? yes -> tell; it failed (loader skipped it) -> put the previous code back automatically
async function healCheck() {
  const c = store.get('sai_heal_check', null); if (!c || /preview=1/.test(location.search)) return;
  if (now() - (c.t || 0) > 2 * 864e5) { store.set('sai_heal_check', null); return; }
  if (window.__SAI_DEV_VER === c.ver) { store.set('sai_heal_check', null); addSys('✅ Auto-solve fix (test v' + c.ver + ') boot ayyindi, pani chestondi. Bagunte ☰ → 🚀 Publish.'); return; }
  if (localStorage.getItem('sai_dev_skip') !== c.ver || !ghReady() || !c.prevCommit) return;
  store.set('sai_heal_check', null);
  const steps = [[false, 'Test v' + c.ver + ' phone lo boot avvaledu']];
  try {
    const old = await ghGetFile('app-dev.js', c.prevCommit).catch(() => ghGetFile('app.js', c.prevCommit));
    new Function(old.text);
    const cur = await ghGetFile('app-dev.js'); const dv = await ghGetFile('dev.json'); const nv = bumpVersion(c.ver);
    await ghPutFile('app-dev.js', old.text, cur.sha, 'Sai Agent auto-solve rollback: v' + c.ver + ' did not boot (test)');
    await ghPutFile('dev.json', JSON.stringify({ version: nv }, null, 2) + '\n', dv.sha, 'Sai Agent auto-solve rollback (test ' + nv + ')');
    steps.push([true, 'Automatic rollback: paatha code (commit ' + String(c.prevCommit).slice(0, 7) + ') test v' + nv + ' ga malli pettanu']);
  } catch (e) { steps.push([false, 'Rollback fail: ' + e.message + ' – `/rollback` try cheyyandi']); }
  report('Auto-solve rollback', steps);
}

let pending = null; // {newSrc, appSha, verSha, newVer, msg, kind}
async function upgrade(what, auto) {
  if (what && !/^core\b/i.test(what) && !(auto && auto.core) && ghReady() && !busy) return upgradePlugin(what, auto);
  if (what) what = what.replace(/^core\s*/i, '');
  if (!ghReady()) { addSys('🛠️ /upgrade kosam Settings lo **GitHub token, owner, repo** pettandi. (Token ki only sai-agent repo access ivvandi.)'); return; }
  if (!what) { addSys('Usage: `/upgrade header lo clock chupinchu`'); return; }
  if (busy) return;
  if (!(auto && auto.quiet)) addSys('🛠️ Upgrade: "' + what + '" – GitHub nunchi app.js testhunna…');
  setBusy(true); curAbort = new AbortController();
  try {
    let cur = await ghGetFile('app.js'); let liveVer = '1.0.0', devVer = '';
    try { liveVer = JSON.parse((await ghGetFile('version.json')).text).version; } catch (_) {}
    try { devVer = JSON.parse((await ghGetFile('dev.json')).text).version; } catch (_) {}
    let devSha; try { const dv = await ghGetFile('app-dev.js'); devSha = dv.sha; if (devVer && cmpV(devVer, liveVer) > 0) cur = { text: dv.text, sha: dv.sha }; } catch (_) {}
    const lines = cur.text.split('\n').length;
    if (!(auto && auto.quiet)) addSys('📄 app.js (' + lines + ' lines) vachindi. AI ki change adugutunna… (1-2 min pattochu)');
    const sys = 'You are an expert JavaScript engineer editing a single-file vanilla JS PWA (app.js). No libraries, no build step. ' +
      'Change ONLY what the user asked, nothing extra (no new buttons, messages or features they did not ask for). Real DOM: header top bar, #msgs chat list, div.msg.user/.bot/.sys bubbles (el._m = message object, chat = array, saveChat()), #inp text box, #send button. ' +
      'Return ONLY edit blocks in this exact format, as many as needed, nothing else (no prose before or after):\n' +
      '<<<<<<< SEARCH\n<exact existing lines copied from app.js>\n=======\n<new lines>\n>>>>>>> REPLACE\n' +
      'Rules: SEARCH text must match the file exactly (including indentation) and be unique; keep blocks small; keep all existing features and the self-heal/self-update code working; ' +
      'keep window.__SAI_BOOTED = true at the end of init; do not use external libraries; keep UI text in simple Tenglish. ' +
      'If the file is better rewritten whole, instead return the complete new file inside one ```js code block.';
    const msgs = [{ role: 'system', content: sys }, { role: 'user', content: 'CHANGE REQUEST: ' + what + '\n\nCURRENT app.js:\n```js\n' + cur.text + '\n```' }];
    // big prompt: prefer Gemini (big free token limits), longer timeout
    const res = await callLLM(msgs, null, curAbort.signal, { prefer: (auto && auto.prefer) || (S.geminiKey ? 'gemini' : null), timeoutMs: 120000, temperature: 0.2, maxTokens: 32000 });
    const reply = stripThink(res.text);
    let newSrc, hunks;
    if (reply.indexOf('<<<<<<< SEARCH') > -1) {
      const r = applyEdits(cur.text, reply.replace(/\r\n/g, '\n'));
      if (!r.count) throw new Error('AI edits parse avvaledu');
      newSrc = r.out; hunks = r.hunks;
    } else {
      const m = reply.match(/```(?:js|javascript)?\n([\s\S]*?)```/);
      if (!m || m[1].length < cur.text.length * 0.5) throw new Error('AI full file ivvaledu / chala chinnadi – refuse chestunna');
      newSrc = m[1];
      const d = simpleDiff(cur.text, newSrc);
      hunks = [{ find: d.removed.join('\n'), rep: d.added.join('\n'), line: d.start }];
    }
    if (newSrc === cur.text) throw new Error('Emi maarpu ledu');
    try { new Function(newSrc); } catch (e) { throw new Error('Kotha code lo SYNTAX ERROR – apply cheyyanu: ' + e.message); }
    if (newSrc.indexOf('__SAI_BOOTED') === -1) throw new Error('Kotha code lo boot marker (__SAI_BOOTED) ledu – refuse');
    const ver = await ghGetFile('dev.json').catch(() => ({ text: '{"version":"0"}', sha: undefined }));
    const oldVer = devVer && cmpV(devVer, liveVer) > 0 ? devVer : liveVer;
    pending = { kind: 'upgrade', dev: true, newSrc, oldSrc: cur.text, appSha: devSha, verSha: ver.sha, newVer: bumpVersion(oldVer), msg: 'Sai Agent /upgrade: ' + what.slice(0, 80), hunks, via: res.provider.name };
    const add = newSrc.split('\n').length - lines;
    addSys('✅ AI ' + hunks.length + ' change(s) suggest chesindi (' + (add >= 0 ? '+' : '') + add + ' lines, via ' + res.provider.name + '). Syntax check pass ✔️\nKinda **Preview** chusi **Apply** nokkandi.');
    if (auto || S.autoUpgrade !== false) { setBusy(false); await autoApply(what, auto); return; }
    showUpgradeCard();
  } catch (e) {
    if (auto && auto.heal && e.name !== 'AbortError') { setBusy(false); return healNext(auto.heal, e.message); }
    if (auto && auto.retry !== false && e.name !== 'AbortError' && !/token|owner|repo|401|403|404/i.test(e.message)) { setBusy(false); addSys('🔁 Auto-solve: modati try fail (' + e.message.slice(0, 80) + ') – malli try chestunna…'); return upgrade(what + '\n(Previous attempt failed: ' + e.message.slice(0, 200) + ')', { retry: false }); }
    if (e.name === 'AbortError') addSys('⏹ Upgrade aapesam.');
    else addSys('❌ Upgrade fail: ' + e.message);
    logHealth('warn', 'upgrade: ' + e.message);
  } finally { setBusy(false); }
}
function showUpgradeCard() {
  const d = document.createElement('div'); d.className = 'msg sys';
  d.innerHTML = '<b>' + (pending.kind === 'rollback' ? '↩️ Rollback ready' : '🛠️ Upgrade ready') + '</b> → v' + esc(pending.newVer) + '<div class="chips"><button class="chip" data-a="pv">👀 Preview</button><button class="chip" data-a="ap">✅ Apply</button><button class="chip" data-a="no">✕ Cancel</button></div>';
  d.querySelector('[data-a=pv]').onclick = openPreview;
  d.querySelector('[data-a=ap]').onclick = () => applyPending(d);
  d.querySelector('[data-a=no]').onclick = () => { pending = null; d.remove(); toast('Cancel chesam'); };
  msgsEl().appendChild(d); scrollDown();
}
function openPreview() {
  if (!pending) return;
  openSheet(head('👀 Preview v' + esc(pending.newVer)) +
    '<div class="hint">Changes (red = teesesinavi, green = kothavi):</div><div class="diff">' + diffHtml(pending.hunks) + '</div>' +
    '<h3>Live test (data save avvadu)</h3><div id="pvStat" class="hint">Loading…</div><iframe id="pvframe" title="preview"></iframe>' +
    '<div style="margin-top:10px"><button class="btn pri" id="pvApply">✅ Apply</button><button class="btn" data-close>Close</button></div>', (p) => {
    try { localStorage.setItem('sai_preview_src', pending.newSrc); } catch (e) { $('#pvStat', p).textContent = 'Preview save fail: ' + e.message; }
    const f = $('#pvframe', p);
    f.onload = () => setTimeout(() => {
      let ok = false; try { ok = f.contentWindow.__SAI_BOOTED === true; } catch (_) {}
      const st = $('#pvStat', p); if (st) st.textContent = ok ? '✅ Kotha version boot ayyindi' : '❌ Kotha version boot avvaledu – Apply cheyyakandi!';
      if (!ok && pending) pending.previewFailed = true;
    }, 1500);
    f.src = 'index.html?preview=1&t=' + now();
    $('#pvApply', p).onclick = () => { closeSheet(); applyPending(null); };
  });
}
async function applyPending(card) {
  if (!pending || busy) return;
  if (pending.previewFailed && !confirm('Preview lo boot avvaledu. Ayina apply cheyyala?')) return;
  try { new Function(pending.newSrc); } catch (e) { addSys('❌ Syntax error – refuse: ' + e.message); return; }
  setBusy(true);
  try {
    const before = await gh('/commits/' + encodeURIComponent(S.ghBranch || 'main'));
    const r1 = await ghPutFile(pending.dev ? 'app-dev.js' : 'app.js', pending.newSrc, pending.appSha, pending.msg + (pending.dev ? ' (test)' : ''));
    const r2 = await ghPutFile(pending.dev ? 'dev.json' : 'version.json', JSON.stringify({ version: pending.newVer }, null, 2) + '\n', pending.verSha, pending.msg + ' (' + (pending.dev ? 'test ' : 'version ') + pending.newVer + ')');
    if (pending.dev) localStorage.setItem('sai_dev', '1');
    if (pending.kind === 'upgrade') {
      upgrades.push({ t: now(), msg: pending.msg, prevCommit: before.sha, commit: (r2.commit || r1.commit || {}).sha, version: pending.newVer });
    } else {
      upgrades.pop();
    }
    if (upgrades.length > 20) upgrades = upgrades.slice(-20);
    store.set(K.upg, upgrades);
    addSys(pending.dev ? '🧪 Test version v' + pending.newVer + ' save ayyindi – meeku matrame (1-2 min lo). Bagunte ☰ → 🚀 **Publish** nokkandi, appudu andariki.' : '🚀 Commit ayyindi (v' + pending.newVer + '). GitHub Pages ~1-2 min lo deploy chestundi; app auto ga update avthundi. Problem vasthe `/rollback`.');
    pending = null; if (card) card.remove();
    [90, 180, 300].forEach((s) => setTimeout(() => checkUpdate(false), s * 1000));
  } catch (e) {
    addSys('❌ Commit fail: ' + e.message + (/409|422/.test(e.message) ? '\n(File GitHub lo maarindi – malli /upgrade cheyyandi)' : ''));
  } finally { setBusy(false); }
}
async function rollback() {
  if (!ghReady()) { addSys('Settings lo GitHub details pettandi.'); return; }
  const last = upgrades[upgrades.length - 1];
  if (!last) { addSys('Rollback cheyyadaniki ee phone nunchi chesina upgrades levu.'); return; }
  setBusy(true);
  try {
    const old = await ghGetFile('app.js', last.prevCommit);
    const cur = await ghGetFile('app.js');
    const ver = await ghGetFile('version.json');
    let v = '1.0.0'; try { v = JSON.parse(ver.text).version; } catch (_) {}
    try { new Function(old.text); } catch (e) { throw new Error('Paatha code lo kuda syntax error: ' + e.message); }
    const d = simpleDiff(cur.text, old.text);
    pending = { kind: 'rollback', newSrc: old.text, appSha: cur.sha, verSha: ver.sha, newVer: bumpVersion(v), msg: 'Sai Agent /rollback to ' + last.prevCommit.slice(0, 7), hunks: [{ find: d.removed.join('\n'), rep: d.added.join('\n'), line: d.start }] };
    addSys('↩️ "' + last.msg + '" ni venakki teesukelthunna (commit ' + last.prevCommit.slice(0, 7) + '). Apply nokkandi.');
    showUpgradeCard();
  } catch (e) { addSys('❌ Rollback fail: ' + e.message); }
  finally { setBusy(false); }
}

/* ================= Wiring ================= */
function autoGrow() { const i = $('#inp'); i.style.height = 'auto'; i.style.height = Math.min(i.scrollHeight, 140) + 'px'; }
function renderAll() { applyTheme(); renderChat(); renderTodoBadge(); updateDot(); showVer(); }

function init() {
  setTimeout(() => { if (now() - (store.get('sai_freecheck_t', 0) || 0) > 30 * 864e5) freeCheck(false).catch(() => {}); }, 9000);
  const ld = $('#loading'); if (ld) ld.remove();
  $('#send').onclick = () => send();
  $('#stop').onclick = () => { if (curAbort) curAbort.abort(); try { speechSynthesis.cancel(); } catch (_) {} };
  $('#mic').onclick = toggleMic;
  setupAttach();
  $('#bSet').onclick = () => openSettings(false);
  $('#bMem').onclick = openMemory;
  $('#bTodo').onclick = openTodos;
  $('#bHealth').onclick = openHealth;
  $('#sheet').onclick = (e) => { if (e.target.id === 'sheet') closeSheet(); };
  const inp = $('#inp');
  inp.addEventListener('input', autoGrow);
  inp.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.shiftKey && !/Android|iPhone/i.test(navigator.userAgent)) { e.preventDefault(); send(); } });
  // delegated: copy buttons + welcome chips
  $('#msgs').addEventListener('click', (e) => {
    const rn = e.target.closest('.run');
    if (rn) { showAppPreview({ name: 'Code run', html: rn.parentElement.querySelector('code').textContent }); return; }
    const cp = e.target.closest('.cp');
    if (cp) {
      const code = cp.parentElement.querySelector('code').textContent;
      (navigator.clipboard ? navigator.clipboard.writeText(code) : Promise.reject()).then(() => toast('📋 Copy ayyindi'), () => {
        const ta = document.createElement('textarea'); ta.value = code; document.body.appendChild(ta); ta.select(); try { document.execCommand('copy'); toast('📋 Copy ayyindi'); } catch (_) {} ta.remove();
      });
      return;
    }
    const chip = e.target.closest('.chip');
    if (chip && !chip.dataset.a) { send(chip.textContent); return; }
    if (e.target.closest('a,button,img,input,textarea,select,pre,video,audio,.mtbar')) return;
    if (window.getSelection && String(window.getSelection()).length) return; // user is selecting text
    const mb = e.target.closest('.msg');
    if (mb && mb._m && !mb.classList.contains('cursor')) openMsgTools(mb); else closeMsgTools();
  });
  msgToolsCss();
  renderAll();
  if (LKG_MODE) logHealth('warn', 'Safe mode (last-known-good) lo boot ayyindi');

  if (!PREVIEW) {
    // service worker
    if ('serviceWorker' in navigator && location.protocol !== 'file:') {
      navigator.serviceWorker.register('sw.js').catch((e) => logHealth('warn', 'SW register fail: ' + e.message));
    }
    const ju = localStorage.getItem('sai_just_updated');
    if (ju) { localStorage.removeItem('sai_just_updated'); setTimeout(() => toast('🎉 Kotha version vachindi, update ayyindi (v' + ju + ')', 4000), 600); }
    // first LKG copy
    if (!LKG_MODE && window.caches) caches.open('sai-lkg').then((c) => c.match('app.js')).then((h) => { if (!h) saveLKG(window.__APP_SRC, localStorage.getItem(K.ver)); }).catch(() => {});
    // update check on launch + every 6h
    setTimeout(() => checkUpdate(false), 1500);
    setInterval(() => checkUpdate(false), 6 * 60 * 60 * 1000);
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible') {
        checkReminders();
        const last = parseInt(localStorage.getItem('sai_last_check') || '0', 10);
        if (now() - last > 6 * 60 * 60 * 1000) checkUpdate(false);
      }
    });
    setInterval(checkReminders, 20000); checkReminders();
    if (!S.setupDone) setTimeout(() => openSettings(true), 300);
  }
  window.addEventListener('online', updateDot);
  window.addEventListener('offline', () => { toast('📴 Offline – internet vachaka AI pani chestundi'); });

  // test / debug hooks
  window.SaiAgent = { editImage, localVfx, gradioCall, imgUrl, hfImage, imgFallback, exactPrompt, hfVideo, makeVideosMany, makeSlideshow, puterPublish, makeVideo, buildApp, extractHtml, callLLM, providers, processTags, md, applyEdits, checkUpdate, state: () => ({ S, chat, memory, todos, provStats }) };

  // boot OK -> reset watchdog counter
  if (!PREVIEW && !LKG_MODE) localStorage.setItem('sai_boot_fails', '0');
  window.__SAI_BOOTED = true;
  try { drawerBoot(); } catch (e) { logHealth('warn', 'drawer: ' + e.message); }
  try { cloudBoot(); } catch (e) { logHealth('warn', 'cloud: ' + e.message); }
  setTimeout(() => { loadPlugins().catch((e) => logHealth('warn', 'plugins: ' + e.message)); }, 300);
  if (!/preview=1/.test(location.search)) setTimeout(showAfterUpgrade, 800);
  setTimeout(() => { healCheck().catch((e) => logHealth('warn', 'heal check: ' + e.message)); }, 2500);
}

init();
})();
