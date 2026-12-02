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
  geminiModel: 'gemini-2.5-flash',
  orModel: 'openrouter/free',
  usePollinations: true,
  theme: 'dark', voiceLang: 'te-IN', tts: false,
  ghToken: '', ghOwner: '', ghRepo: 'sai-agent', ghBranch: 'main',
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
let chat = store.get(K.chat, []);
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
const saveSettings = () => store.set(K.settings, S);
const saveChat = () => { if (chat.length > 200) chat = chat.slice(-200); store.set(K.chat, chat); };
const saveMem = () => store.set(K.mem, memory);
const saveTodos = () => store.set(K.todos, todos);
const saveProv = () => store.set(K.prov, provStats);

/* ================= Global error catcher + UI auto-recover ================= */
let recovering = false;
function onGlobalError(msg) {
  logHealth('error', msg);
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
      out.push('<div class="cb"><button class="cp">Copy</button><pre><code data-lang="' + esc(lang) + '">' + esc(code.replace(/\n$/, '')) + '</code></pre></div>');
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
const TAG_RE = /\[(REMEMBER|TODO|IMAGE)\s*:\s*([^\]]*)\]/gi;
function stripThink(t) { return t.replace(/<think>[\s\S]*?(<\/think>|$)/g, ''); }
function visibleText(t) {
  // hide complete tags and a half-written tag at the end while streaming
  return stripThink(t).replace(TAG_RE, '').replace(/\[(R|RE|REM|REME|REMEM|REMEMB|REMEMBE|REMEMBER|T|TO|TOD|TODO|I|IM|IMA|IMAG|IMAGE)(\s*:[^\]]*)?$/i, '').replace(/\n{3,}/g, '\n\n').trim();
}
function imgUrl(prompt) {
  const seed = Math.floor(Math.random() * 1e9);
  return 'https://image.pollinations.ai/prompt/' + encodeURIComponent(prompt.trim().slice(0, 600)) + '?width=768&height=768&nologo=true&seed=' + seed;
}
function processTags(raw) {
  const images = [], notes = [];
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
      todos.push({ id: now() + Math.random(), text: txt || body, due, done: false, notified: false, t: now() });
      notes.push('✅ To-do add chesa: ' + (txt || body) + (due ? ' (⏰ ' + fmtTime(due) + ')' : ''));
    } else if (kind === 'IMAGE') {
      images.push(imgUrl(body));
    }
  }
  if (notes.length) { saveMem(); saveTodos(); }
  return { text: visibleText(raw), images, notes };
}

/* ================= System prompt ================= */
function systemPrompt() {
  const d = new Date();
  const dt = d.toLocaleString('en-IN', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric', hour: 'numeric', minute: '2-digit', hour12: true });
  let tz = ''; try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone; } catch (_) {}
  const iso = new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  const mem = memory.length ? memory.map((m) => '- ' + m.text).join('\n') : '(inka emi levu)';
  const open = todos.filter((t) => !t.done).slice(-15).map((t) => '- ' + t.text + (t.due ? ' (due ' + fmtTime(t.due) + ')' : '')).join('\n') || '(levu)';
  return `You are "${APP_NAME}", Sai's own personal AI agent running on his Android phone (he lives in Andhra Pradesh, India).
STYLE: Reply in the SAME style the user writes: Tenglish (Telugu words in Latin/English letters, mixed with English) -> reply in Tenglish; Telugu script -> Telugu script; English -> English. Keep it short, friendly, practical, like a smart friend. Use simple words. Use markdown only when useful (lists, code blocks).
NOW: ${dt} (local time ${iso}, timezone ${tz || 'Asia/Kolkata'}).

SPECIAL TAGS (the app reads and hides them; use them exactly, each on its own line):
- [REMEMBER: short fact] -> when the user tells a lasting personal fact or preference worth remembering (name, likes, family, goals). Do not repeat facts already in memory.
- [TODO: task text | YYYY-MM-DDTHH:MM] -> when the user asks for a reminder/to-do. Time part is optional; use local time in that ISO format.
- [IMAGE: detailed English image prompt] -> when the user asks to draw/generate/create an image or photo.
Never explain the tags. Do not invent facts; if unsure, say so.

MEMORY (facts about the user):
${mem}

OPEN TO-DOS:
${open}`;
}

/* ================= Providers + fallback chain ================= */
const FAIL_SKIP_MS = 10 * 60 * 1000;
const TIMEOUT_MS = 20000;
function providers() {
  const list = [];
  const gm = String(S.groqModels || '').split(',').map((x) => x.trim()).filter(Boolean);
  if (S.groqKey) gm.forEach((m) => list.push({ id: 'groq', name: 'Groq', url: 'https://api.groq.com/openai/v1/chat/completions', key: S.groqKey, model: m, stream: true }));
  if (S.geminiKey) list.push({ id: 'gemini', name: 'Gemini', url: 'https://generativelanguage.googleapis.com/v1beta/openai/chat/completions', key: S.geminiKey, model: (S.geminiModel || 'gemini-2.5-flash').trim(), stream: true });
  if (S.orKey) list.push({ id: 'openrouter', name: 'OpenRouter', url: 'https://openrouter.ai/api/v1/chat/completions', key: S.orKey, model: (S.orModel || 'openrouter/free').trim(), stream: true, extraHeaders: { 'X-Title': 'Sai Agent' } });
  if (S.usePollinations !== false) list.push({ id: 'pollinations', name: 'Pollinations (no key)', url: 'https://text.pollinations.ai/openai', key: '', model: 'openai', stream: false });
  return list;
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
  const onlyPol = live.every((p) => p.id === 'pollinations');
  throw new Error('Anni AI providers fail ayyayi:\n' + errors.join('\n') + (onlyPol ? '\n\n💡 Pollinations free = 45 sec ki 1 reply matrame. Fast & reliable kosam Settings lo free Groq key pettandi.' : ''));
}

/* ================= Chat rendering ================= */
const msgsEl = () => $('#msgs');
function bubble(m) {
  const d = document.createElement('div');
  d.className = 'msg ' + (m.role === 'user' ? 'user' : m.role === 'sys' ? 'sys' : 'bot');
  if (m.role === 'user') d.textContent = m.content;
  else d.innerHTML = md(m.content);
  (m.images || []).forEach((u) => addImg(d, u));
  if (m.role === 'assistant' && m.via) { const mt = document.createElement('div'); mt.className = 'meta'; mt.textContent = m.via; d.appendChild(mt); }
  return d;
}
function addImg(d, u) {
  const im = document.createElement('img');
  im.className = 'gen'; im.loading = 'lazy'; im.alt = 'AI image'; im.src = u;
  im.onerror = () => { im.replaceWith(Object.assign(document.createElement('div'), { className: 'meta', textContent: '🖼️ Image load avvaledu – malli /img try cheyyandi.' })); };
  const a = document.createElement('a'); a.href = u; a.target = '_blank'; a.rel = 'noopener'; a.appendChild(im);
  d.appendChild(a);
}
function scrollDown() { const el = msgsEl(); if (el) el.scrollTop = el.scrollHeight; }
function renderChat() {
  const el = msgsEl(); el.innerHTML = '';
  if (!chat.length) {
    const w = document.createElement('div'); w.className = 'msg sys';
    w.innerHTML = '<b>Namaskaram Sai! 🙏</b><br>Nenu nee own AI agent. Emaina adugu – Tenglish, Telugu, English edaina ok.<div class="chips">' +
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
  if (!text || busy) return;
  if (textIn == null) { inp.value = ''; autoGrow(); }
  if (!chat.length) msgsEl().innerHTML = ''; // remove welcome card
  if (text.startsWith('/')) { const handled = await command(text); if (handled) return; }
  const um = { role: 'user', content: text, t: now() };
  chat.push(um); saveChat(); msgsEl().appendChild(bubble(um)); scrollDown();
  await ask();
}

async function ask() {
  const hist = chat.filter((m) => m.role === 'user' || m.role === 'assistant').slice(-16).map((m) => ({ role: m.role, content: m.content }));
  const messages = [{ role: 'system', content: systemPrompt() }].concat(hist);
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
  let res = null, stopped = false, partial = '';
  try {
    res = await callLLM(messages, onToken, curAbort.signal);
  } catch (e) {
    if (e.name === 'AbortError') { stopped = true; partial = e.partial || latest; }
    else { d.remove(); setBusy(false); statusEl = null; addSys('❌ ' + e.message + '\n\nHealth 🩺 chudandi leda Settings lo keys check cheyyandi.'); return; }
  }
  if (raf) cancelAnimationFrame(raf);
  d.remove(); statusEl = null;
  const raw = res ? res.text : partial;
  const { text, images, notes } = processTags(raw || '');
  const am = { role: 'assistant', content: (text || (stopped ? '_(aapesam)_' : '…')) + (stopped && text ? '\n\n_(aapesam ⏹)_' : ''), images, t: now(), via: res ? res.provider.name + ' · ' + res.provider.model : 'stopped' };
  chat.push(am);
  notes.forEach((n) => chat.push({ role: 'sys', content: n, t: now() }));
  saveChat();
  msgsEl().appendChild(bubble(am));
  notes.forEach((n) => msgsEl().appendChild(bubble({ role: 'sys', content: n })));
  scrollDown();
  setBusy(false);
  if (notes.length) { renderTodoBadge(); }
  if (S.tts && text && !stopped) speak(text);
}

/* ================= Commands ================= */
const HELP = `**Commands**
- \`/img <prompt>\` – image generate chestundi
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
  switch (cmd) {
    case '/help': addSys(HELP); return true;
    case '/clear': if (confirm('Chat motham clear cheyyala?')) { chat = []; saveChat(); renderChat(); } return true;
    case '/export': exportData(); return true;
    case '/health': openHealth(); return true;
    case '/img': case '/image': {
      if (!arg) { addSys('Usage: `/img a cute cat on a bike`'); return true; }
      const um = { role: 'user', content: text, t: now() }; chat.push(um); msgsEl().appendChild(bubble(um));
      const am = { role: 'assistant', content: '🎨 ' + arg, images: [imgUrl(arg)], t: now(), via: 'Pollinations image' };
      chat.push(am); saveChat(); msgsEl().appendChild(bubble(am)); scrollDown();
      return true;
    }
    case '/upgrade': await upgrade(arg); return true;
    case '/rollback': await rollback(); return true;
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
function speak(text) {
  try {
    if (!window.speechSynthesis) return;
    speechSynthesis.cancel();
    const clean = text.replace(/```[\s\S]*?```/g, ' code ').replace(/[*_`#>]/g, '').slice(0, 1500);
    const u = new SpeechSynthesisUtterance(clean);
    u.lang = /[\u0C00-\u0C7F]/.test(clean) ? 'te-IN' : 'en-IN';
    const v = speechSynthesis.getVoices().find((x) => x.lang && x.lang.replace('_', '-').toLowerCase().startsWith(u.lang.toLowerCase()));
    if (v) u.voice = v;
    speechSynthesis.speak(u);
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
  '<label>Gemini model</label><input id="sGemM" value="' + esc(S.geminiModel) + '">' +
  '<label>OpenRouter model</label><input id="sOrM" value="' + esc(S.orModel) + '">' +
  '<h3>🎨 Look & Voice</h3>' +
  '<div class="row"><div><label>Theme</label><select id="sTheme"><option value="dark">Dark</option><option value="light">Light</option></select></div>' +
  '<div><label>Mic language</label><select id="sLang"><option value="te-IN">Telugu (te-IN)</option><option value="en-IN">English (en-IN)</option></select></div></div>' +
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
      S.tts = $('#sTts', p).checked; S.autoSendVoice = $('#sAuto', p).checked;
      S.ghToken = $('#sGhT', p).value.trim(); S.ghOwner = $('#sGhO', p).value.trim(); S.ghRepo = $('#sGhR', p).value.trim(); S.ghBranch = $('#sGhB', p).value.trim() || 'main';
      S.setupDone = true;
      // new keys -> forget old "bad key" blocks
      Object.keys(provStats).forEach((k) => { if (k.endsWith('|*')) delete provStats[k]; else provStats[k].failUntil = 0; });
      saveProv(); saveSettings(); applyTheme(); updateDot();
    };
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
async function ghPutFile(name, text, sha, message) {
  return gh('/contents/' + name, { method: 'PUT', body: { message, content: utf8ToB64(text), sha, branch: S.ghBranch || 'main' } });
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

let pending = null; // {newSrc, appSha, verSha, newVer, msg, kind}
async function upgrade(what) {
  if (!ghReady()) { addSys('🛠️ /upgrade kosam Settings lo **GitHub token, owner, repo** pettandi. (Token ki only sai-agent repo access ivvandi.)'); return; }
  if (!what) { addSys('Usage: `/upgrade header lo clock chupinchu`'); return; }
  if (busy) return;
  addSys('🛠️ Upgrade: "' + what + '" – GitHub nunchi app.js testhunna…');
  setBusy(true); curAbort = new AbortController();
  try {
    const cur = await ghGetFile('app.js');
    const lines = cur.text.split('\n').length;
    addSys('📄 app.js (' + lines + ' lines) vachindi. AI ki change adugutunna… (1-2 min pattochu)');
    const sys = 'You are an expert JavaScript engineer editing a single-file vanilla JS PWA (app.js). No libraries, no build step. ' +
      'Return ONLY edit blocks in this exact format, as many as needed, nothing else (no prose before or after):\n' +
      '<<<<<<< SEARCH\n<exact existing lines copied from app.js>\n=======\n<new lines>\n>>>>>>> REPLACE\n' +
      'Rules: SEARCH text must match the file exactly (including indentation) and be unique; keep blocks small; keep all existing features and the self-heal/self-update code working; ' +
      'keep window.__SAI_BOOTED = true at the end of init; do not use external libraries; keep UI text in simple Tenglish. ' +
      'If the file is better rewritten whole, instead return the complete new file inside one ```js code block.';
    const msgs = [{ role: 'system', content: sys }, { role: 'user', content: 'CHANGE REQUEST: ' + what + '\n\nCURRENT app.js:\n```js\n' + cur.text + '\n```' }];
    // big prompt: prefer Gemini (big free token limits), longer timeout
    const res = await callLLM(msgs, null, curAbort.signal, { prefer: S.geminiKey ? 'gemini' : null, timeoutMs: 120000, temperature: 0.2, maxTokens: 32000 });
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
    const ver = await ghGetFile('version.json').catch(() => ({ text: '{"version":"1.0.0"}', sha: undefined }));
    let oldVer = '1.0.0'; try { oldVer = JSON.parse(ver.text).version; } catch (_) {}
    pending = { kind: 'upgrade', newSrc, oldSrc: cur.text, appSha: cur.sha, verSha: ver.sha, newVer: bumpVersion(oldVer), msg: 'Sai Agent /upgrade: ' + what.slice(0, 80), hunks, via: res.provider.name };
    const add = newSrc.split('\n').length - lines;
    addSys('✅ AI ' + hunks.length + ' change(s) suggest chesindi (' + (add >= 0 ? '+' : '') + add + ' lines, via ' + res.provider.name + '). Syntax check pass ✔️\nKinda **Preview** chusi **Apply** nokkandi.');
    showUpgradeCard();
  } catch (e) {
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
    const r1 = await ghPutFile('app.js', pending.newSrc, pending.appSha, pending.msg);
    const r2 = await ghPutFile('version.json', JSON.stringify({ version: pending.newVer }, null, 2) + '\n', pending.verSha, pending.msg + ' (version ' + pending.newVer + ')');
    if (pending.kind === 'upgrade') {
      upgrades.push({ t: now(), msg: pending.msg, prevCommit: before.sha, commit: (r2.commit || r1.commit || {}).sha, version: pending.newVer });
    } else {
      upgrades.pop();
    }
    if (upgrades.length > 20) upgrades = upgrades.slice(-20);
    store.set(K.upg, upgrades);
    addSys('🚀 Commit ayyindi (v' + pending.newVer + '). GitHub Pages ~1-2 min lo deploy chestundi; app auto ga update avthundi. Problem vasthe `/rollback`.');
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
  const ld = $('#loading'); if (ld) ld.remove();
  $('#send').onclick = () => send();
  $('#stop').onclick = () => { if (curAbort) curAbort.abort(); try { speechSynthesis.cancel(); } catch (_) {} };
  $('#mic').onclick = toggleMic;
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
    const cp = e.target.closest('.cp');
    if (cp) {
      const code = cp.parentElement.querySelector('code').textContent;
      (navigator.clipboard ? navigator.clipboard.writeText(code) : Promise.reject()).then(() => toast('📋 Copy ayyindi'), () => {
        const ta = document.createElement('textarea'); ta.value = code; document.body.appendChild(ta); ta.select(); try { document.execCommand('copy'); toast('📋 Copy ayyindi'); } catch (_) {} ta.remove();
      });
      return;
    }
    const chip = e.target.closest('.chip');
    if (chip && !chip.dataset.a) send(chip.textContent);
  });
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
  window.SaiAgent = { callLLM, providers, processTags, md, applyEdits, checkUpdate, state: () => ({ S, chat, memory, todos, provStats }) };

  // boot OK -> reset watchdog counter
  if (!PREVIEW && !LKG_MODE) localStorage.setItem('sai_boot_fails', '0');
  window.__SAI_BOOTED = true;
}

init();
})();
