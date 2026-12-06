// YouTube Robot tab: schedule + live status, Na Stories (write/edit own story or idea -> video), Videos (tap = full script)
(() => {
  const R = 'Saibabu-Dev-Test/Sai-agent';
  const RAW = 'https://raw.githubusercontent.com/' + R + '/state/';
  const JOBS = [['long0', '07:00', 'Long video (facts/tech)'], ['short0', '09:00', 'Short: Ramayanam (animated)'], ['short1', '12:00', 'Short: India trending'],
    ['short2', '15:00', 'Short: World trending'], ['short3', '18:00', 'Short: World trending'], ['long1', '19:00', 'Long video (facts/tech)'],
    ['film0', '20:00', 'Short film (animated)'], ['series0', '20:30', 'Series episode (animated)'], ['short4', '21:00', 'Short: Mahabharatam (animated)'], ['short5', '22:00', 'Short: Bhagavad Gita (animated)']];
  const LANGS = [['te', 'తెలుగు Telugu'], ['hi', 'हिंदी Hindi'], ['en', 'English'], ['ta', 'தமிழ் Tamil'], ['kn', 'ಕನ್ನಡ Kannada'], ['ml', 'മലയാളം Malayalam']];
  const KINDS = [['short', 'Short (30 sec – 2 min)'], ['long', 'Long video (8–11 min)'], ['film', 'Animated film (8–9 min)']];
  const ST = { draft: '📝 Draft', queued: '⏳ Queue lo (free time lo video avtundi)', done: '✅ Video ready', fail: '❌ Fail' };
  SA.addCSS(`.ytr{font-size:14px}.ytr h4{margin:12px 0 6px}.ytr .row{display:flex;gap:8px;align-items:center;padding:7px 0;border-bottom:1px solid var(--bd)}
  .ytr .tap{cursor:pointer}.ytr .t{width:48px;color:var(--mut);flex:none}.ytr .s{margin-left:auto;flex:none}.ytr a{color:var(--acc)}.ytr .live{padding:8px;border:1px solid var(--acc);border-radius:10px;margin:6px 0}
  .ytr button{background:var(--bg2);color:var(--fg);border:1px solid var(--bd);border-radius:8px;padding:7px 11px;margin:2px}.ytr button.on,.ytr button.pri{background:var(--acc);color:#fff;border-color:var(--acc)}
  .ytr .tabs{display:flex;gap:4px;margin-bottom:8px;flex-wrap:wrap}.ytr input,.ytr select,.ytr textarea{width:100%;box-sizing:border-box;background:var(--bg);color:var(--fg);border:1px solid var(--bd);border-radius:8px;padding:8px;font:inherit;margin:4px 0}
  .ytr textarea{min-height:240px;line-height:1.5}.ytr .mut{color:var(--mut);font-size:12px}.ytr .scr{white-space:pre-wrap;line-height:1.6;background:var(--bg);border:1px solid var(--bd);border-radius:8px;padding:10px;max-height:60vh;overflow:auto}
  .ytr label{display:block;margin-top:6px;color:var(--mut);font-size:12px}`);
  const INFO = `YOUTUBE ROBOT (Sai Agent, GitHub Actions, free):
- Daily 10 videos (IST): 07:00 long video (facts/tech, 8-11 min) | 09:00 Short Ramayanam (animated) | 12:00 Short India trending news | 15:00 + 18:00 Shorts world trending | 19:00 long video | 20:00 animated short film (new genre daily) | 20:30 series episode | 21:00 Short Mahabharatam | 22:00 Short Bhagavad Gita.
- Episodes by date: 2026-12-06 = Ep 1 for every series, next day Ep 2, then Ep 3... ("Ep N" in title). Short film and long videos are a new topic every day.
- Upload on time: robot starts 35-60 min early and schedules YouTube publish at the slot time; if late, it goes public at once. Voice Telugu, subtitles in other languages.
- Thumbnails: long/film get 3 styles; each one is live 24 h, the one with most views stays. Shorts feed does not show custom thumbnails.
- Na Stories tab: write own story or idea, AI improve, "Video cheyyi" -> made in free time between slots (15-40 min).
- Videos tab: tap a video = full script/dialogues.
- Phone notification for every upload: ntfy app, topic sai-yt-7d8a4afb7e.
- Copyright: story, voice, pictures original (AI tools), no music/clips. "Altered or synthetic content" label is on.
MONETIZATION (YouTube Partner Program):
- Cannot be switched on by the robot or any app. YouTube turns it on only after the channel qualifies and the owner applies.
- Full ads: 1,000 subscribers + 4,000 public watch hours in last 12 months, OR 1,000 subscribers + 10 million public Shorts views in last 90 days.
- Early tier (fan funding, memberships, Super Thanks): 500 subscribers + 3 public uploads in 90 days + 3,000 watch hours (12 months) or 3 million Shorts views (90 days).
- Also needed: 2-step verification on the Google account, no active Community Guidelines strike, follow monetization policies, live in an eligible country (India is eligible), one linked AdSense account.
- How to apply: YouTube Studio app/site -> Earn -> "Get notified when eligible", then Apply, accept terms, link AdSense; review usually takes about a month.
- Risk: repetitive or mass-produced AI content can be rejected ("inauthentic content"). Original stories, own voice style and real value help.
- Long video watch time counts towards 4,000 hours; Shorts views do not count as watch hours.`;
  SA.addKnowledge && SA.addKnowledge('youtube-robot', INFO);
  const ist = () => new Date(Date.now() + 19800000);
  const j = async (u) => { const r = await fetch(u + (u.includes('?') ? '&' : '?') + 't=' + Date.now(), { cache: 'no-store' }); if (!r.ok) throw new Error(r.status); return r.json(); };
  const ago = (s) => { const m = Math.round((Date.now() - new Date(s)) / 60000); return m < 60 ? m + ' min mundu' : Math.round(m / 60) + ' gantala mundu'; };
  const b64e = (s) => btoa(unescape(encodeURIComponent(s)));
  const b64d = (s) => decodeURIComponent(escape(atob(String(s).replace(/\n/g, ''))));
  const E = SA.esc;
  // GitHub (owner token inside app; plugin never sees it). Public read falls back to the open API.
  async function ghGet(path) {
    try { if (SA.github) return await SA.github(path); } catch (e) { if (!/404/.test(e.message) && !/token ledu/.test(e.message)) throw e; if (/404/.test(e.message)) return null; }
    const r = await fetch('https://api.github.com/repos/' + R + path, { cache: 'no-store' }); if (r.status === 404) return null; if (!r.ok) throw new Error('GitHub ' + r.status); return r.json();
  }
  async function getFile(dir, id) { const f = await ghGet('/contents/' + dir + '/' + id + '.json?ref=state'); return f ? { data: JSON.parse(b64d(f.content)), sha: f.sha } : null; }
  async function putStory(s, sha) {
    if (!SA.github) throw new Error('App update kavali – app close chesi malli open cheyyandi');
    return SA.github('/contents/stories/' + s.id + '.json', { method: 'PUT', body: { message: 'story ' + s.id + ' ' + s.status, content: b64e(JSON.stringify(s, null, 1)), branch: 'state', ...(sha ? { sha } : {}) } });
  }
  const startRobot = () => SA.github('/actions/workflows/youtube-auto.yml/dispatches', { method: 'POST', body: { ref: 'main' } }).catch(() => {});

  let tab = 'sched', box = null;
  function frame(inner) {
    box.innerHTML = '<div class="ytr"><div class="tabs">' + [['sched', '📅 Schedule'], ['stories', '✍️ Na Stories'], ['videos', '🎞️ Videos'], ['info', 'ℹ️ Info & 💰']].map(([k, n]) => `<button data-tab="${k}" class="${tab === k ? 'on' : ''}">${n}</button>`).join('') + '</div><div id="ytr-in">' + inner + '</div></div>';
    box.querySelectorAll('[data-tab]').forEach((b) => (b.onclick = () => { tab = b.dataset.tab; show(); }));
    return box.querySelector('#ytr-in');
  }
  function show() { if (tab === 'sched') return renderSched(); if (tab === 'stories') return renderStories(); if (tab === 'info') { frame('<div class="scr">' + E(INFO) + '</div><div class="mut">Doubts unte chat lo adagandi – ee info tho Sai Agent answer chestundi.</div><a href="https://studio.youtube.com/" target="_blank">💰 YouTube Studio → Earn</a>'); return; } return renderVideos(); }

  async function renderSched() {
    const el = frame('Loading...');
    const today = ist().toISOString().slice(0, 10), now = ist().toISOString().slice(11, 16);
    let done = {}, vids = [], runs = [];
    try { done = await j(RAW + 'done.json'); } catch (_) {}
    try { vids = await j(RAW + 'videos.json'); } catch (_) {}
    try { runs = (await j('https://api.github.com/repos/' + R + '/actions/workflows/youtube-auto.yml/runs?per_page=10')).workflow_runs || []; } catch (_) {}
    const d = done[today] || []; const live = runs.find((r) => r.status !== 'completed');
    let h = '<button id="ytr-ref">🔄 Refresh</button>';
    h += live ? `<div class="live">🟢 <b>Ippudu pani chestondi</b> (start ${ago(live.created_at)})<br><a href="${live.html_url}" target="_blank">Live steps chudu →</a></div>` : '<div class="live">⏸️ Ippudu emi run avvatledu (prati 15 min ki check chestundi)</div>';
    h += `<h4>Ivvala schedule (${today}, IST)</h4>`;
    for (const [k, t, name] of JOBS) {
      const v = vids.filter((x) => x.day === today && x.key === k).pop(); const fails = d.filter((x) => x === 'fail:' + k).length;
      const st = d.includes(k) ? (v ? '✅ Upload ayyindi' : '✅ Done') : fails >= 3 ? '❌ Fail (3 sarlu)' : fails ? `⚠️ Fail ${fails}, malli try` : t <= now ? '🕒 Queue lo' : '⌛ ' + t + ' ki';
      h += `<div class="row ${v ? 'tap' : ''}" ${v ? `data-vid="${E(v.vid || '')}" data-url="${E(v.url)}"` : ''}><span class="t">${t}</span><span>${E(name)}</span><span class="s">${st}</span></div>`;
    }
    h += '<h4>Recent runs</h4>' + runs.slice(0, 6).map((r) => `<div class="row"><span>${r.status === 'completed' ? (r.conclusion === 'success' ? '✅' : '❌') : '🟢'}</span><span>${ago(r.created_at)}</span><a class="s" href="${r.html_url}" target="_blank">Log →</a></div>`).join('');
    el.innerHTML = h; el.querySelector('#ytr-ref').onclick = show; bindVid(el);
  }

  function bindVid(el) { el.querySelectorAll('[data-url]').forEach((r) => (r.onclick = (e) => { if (e.target.tagName === 'A') return; openScript(r.dataset.vid || (r.dataset.url.match(/([\w-]{11})$/) || [])[1], r.dataset.url); })); }

  async function renderVideos() {
    const el = frame('Loading...'); let vids = [];
    try { vids = await j(RAW + 'videos.json'); } catch (_) {}
    el.innerHTML = '<div class="mut">Video meeda tap cheste full script / dialogues open avtayi.</div>' + (vids.length ? vids.slice().reverse().map((v) =>
      `<div class="row tap" data-vid="${E(v.vid || '')}" data-url="${E(v.url)}"><span class="t">${E((v.time || '').slice(5, 10))}</span><span>${String(v.key || '').startsWith('story:') ? '✍️ ' : ''}${E(v.title || v.key)}</span><a class="s" href="${E(v.url)}" target="_blank">▶️</a></div>`).join('') : '<div class="row">Inka videos levu</div>');
    bindVid(el);
  }

  async function openScript(vid, url) {
    const el = frame('Script open chestunna...');
    let sc = null; try { sc = vid ? (await getFile('scripts', vid) || {}).data : null; } catch (_) {}
    if (!sc) { el.innerHTML = `<button id="bk">← Back</button><div class="live">Ee video script save avvaledu (kotha videos nundi prati video script untundi).</div><a href="${E(url)}" target="_blank">▶️ YouTube lo chudu</a>`; el.querySelector('#bk').onclick = show; return; }
    el.innerHTML = `<button id="bk">← Back</button> <button id="cp">📋 Copy</button> <button id="ed" class="pri">✏️ Edit chesi kotha video</button>
      <h4>${E(sc.title || '')}</h4><div class="mut">${E(sc.time || '')} · ${E(sc.lang || '')} · <a href="${E(sc.url || url)}" target="_blank">▶️ YouTube lo chudu</a></div><div class="scr">${E(sc.script || '')}</div>`;
    el.querySelector('#bk').onclick = show;
    el.querySelector('#cp').onclick = () => { navigator.clipboard && navigator.clipboard.writeText(sc.script || ''); SA.toast('Copy ayyindi'); };
    el.querySelector('#ed').onclick = () => { tab = 'stories'; editStory({ title: (sc.title || '').replace(/\s*#Shorts/i, ''), lang: sc.lang || 'te', kind: (sc.script || '').split(/\s+/).length > 400 ? 'long' : 'short', mode: 'story', text: sc.script || '' }); };
  }

  async function renderStories() {
    const el = frame('Loading...'); let list = [];
    try { const d = await ghGet('/contents/stories?ref=state'); list = Array.isArray(d) ? d.filter((f) => /\.json$/.test(f.name)) : []; } catch (e) { el.innerHTML = '⚠️ ' + E(e.message); return; }
    const items = (await Promise.all(list.map((f) => getFile('stories', f.name.replace(/\.json$/, '')).catch(() => null)))).filter(Boolean).map((x) => x.data).sort((a, b) => String(b.created).localeCompare(String(a.created)));
    const dr = SA.get('draft', null);
    el.innerHTML = '<button class="pri" id="nw">➕ Kotha story / prompt</button>' + (dr && dr.text ? ' <button id="dr">📝 Save avvani draft</button>' : '') +
      '<div class="mut">Meeru rasina story ni robot mee video ga chestundi (schedule videos madhyalo free time lo, sumaru 15–40 min). Prompt/idea iste AI story rasi video chestundi.</div>' +
      (items.length ? items.map((s) => `<div class="row tap" data-id="${E(s.id)}"><span>${E(s.title || 'Untitled')}<br><span class="mut">${E((KINDS.find((k) => k[0] === s.kind) || [])[1] || s.kind)} · ${E(s.lang)} · ${E(ST[s.status] || s.status)}${s.fails && s.status !== 'done' ? ' · fail ' + s.fails : ''}</span></span>${s.url ? `<a class="s" href="${E(s.url)}" target="_blank">▶️</a>` : '<span class="s">✏️</span>'}</div>`).join('') : '<div class="row">Inka stories levu – ➕ tho modalupettandi</div>');
    el.querySelector('#nw').onclick = () => editStory({});
    const db = el.querySelector('#dr'); if (db) db.onclick = () => editStory(dr);
    el.querySelectorAll('[data-id]').forEach((r) => (r.onclick = (e) => { if (e.target.tagName === 'A') return; const s = items.find((x) => x.id === r.dataset.id); editStory(s); }));
  }

  async function editStory(s) {
    s = Object.assign({ title: '', lang: 'te', kind: 'short', mode: 'story', text: '' }, s || {});
    let sha = null;
    if (s.id) { try { const f = await getFile('stories', s.id); if (f) { s = f.data; sha = f.sha; } } catch (_) {} }
    const el = frame('');
    el.innerHTML = `<button id="bk">← Back</button>${s.status ? ' <span class="mut">' + E(ST[s.status] || s.status) + '</span>' : ''}${s.url ? ' <a href="' + E(s.url) + '" target="_blank">▶️ Video</a>' : ''}
      <label>Title</label><input id="ti" maxlength="90" value="${E(s.title)}" placeholder="Video title (meeru ela kavalante ala)">
      <label>Video type</label><select id="ki">${KINDS.map(([k, n]) => `<option value="${k}" ${s.kind === k ? 'selected' : ''}>${n}</option>`).join('')}</select>
      <label>Voice language</label><select id="la">${LANGS.map(([k, n]) => `<option value="${k}" ${s.lang === k ? 'selected' : ''}>${n}</option>`).join('')}</select>
      <label>Em ichharu?</label><select id="mo"><option value="story" ${s.mode !== 'idea' ? 'selected' : ''}>Naa full story – robot ade chadavali</option><option value="idea" ${s.mode === 'idea' ? 'selected' : ''}>Prompt / idea – AI story rasi video cheyyali</option></select>
      <label>Story / dialogues / prompt</label><textarea id="tx" placeholder="Ikkada mee story rayandi... Dialogues ni &quot;double quotes&quot; lo rayandi.">${E(s.text)}</textarea>
      <div class="mut" id="wc"></div>
      <button id="ai">✨ AI tho improve</button> <button id="sv">💾 Save</button> <button id="go" class="pri">🎬 Video cheyyi</button>${s.id ? ' <button id="dl">🗑️ Delete</button>' : ''}`;
    const $ = (q) => el.querySelector(q);
    const read = () => Object.assign(s, { title: $('#ti').value.trim(), kind: $('#ki').value, lang: $('#la').value, mode: $('#mo').value, text: $('#tx').value });
    const wc = () => { const n = ($('#tx').value.trim().match(/\S+/g) || []).length; const k = $('#ki').value; $('#wc').textContent = n + ' words · ' + (k === 'short' ? 'Short ki 80–300 words baguntundi' : '8–11 min ki 1000–1500 words (takkuva unte AI penchutundi)'); SA.set('draft', read()); };
    $('#tx').oninput = wc; $('#ki').onchange = wc; $('#ti').oninput = wc; wc();
    $('#bk').onclick = show;
    $('#ai').onclick = async () => {
      read(); if (!s.text.trim()) return SA.toast('Mundu konchem rayandi');
      $('#ai').textContent = '✨ Rastondi...';
      try {
        const lang = (LANGS.find((l) => l[0] === s.lang) || [, 'Telugu'])[1];
        const out = await SA.ask((s.mode === 'idea' ? 'Write a full original story for a ' + s.kind + ' YouTube video from this idea. ' : 'Improve this story for a ' + s.kind + ' YouTube video: keep the same characters, events and ending, make it flow better, add a strong hook at the start, keep dialogues in double quotes. ') +
          'Write in ' + lang + ' script, natural spoken style. Reply ONLY the story text.\n\n' + s.text, 'You are a story writer for YouTube videos.');
        if (out && out.trim()) { $('#tx').value = out.trim(); if (s.mode === 'idea') $('#mo').value = 'story'; wc(); SA.toast('Update ayyindi – chusi edit cheyyandi'); }
      } catch (e) { SA.toast('AI fail: ' + e.message); }
      $('#ai').textContent = '✨ AI tho improve';
    };
    const save = async (status) => {
      read(); if (!s.text.trim()) return SA.toast('Story khaali ga undi');
      if (!s.id) { s.id = Date.now().toString(36); s.created = ist().toISOString().slice(0, 16); }
      s.status = status; if (status === 'queued') { s.fails = 0; delete s.url; delete s.vid; }
      s.edited = ist().toISOString().slice(0, 16);
      try {
        const r = await putStory(s, sha); sha = r && r.content && r.content.sha; SA.set('draft', null);
        if (status === 'queued') { await startRobot(); SA.say('🎬 **"' + (s.title || 'Mee story') + '"** queue lo pettanu. Schedule videos madhya free time lo robot video chesi upload chestundi – 🎬 → ✍️ Na Stories lo status chudandi.'); }
        else SA.toast('Save ayyindi'); show();
      } catch (e) { SA.toast('Save fail: ' + e.message); }
    };
    $('#sv').onclick = () => save(s.status === 'queued' ? 'queued' : 'draft');
    $('#go').onclick = () => save('queued');
    const dl = $('#dl'); if (dl) dl.onclick = async () => { if (!confirm('Delete cheyyala?')) return; try { await SA.github('/contents/stories/' + s.id + '.json', { method: 'DELETE', body: { message: 'delete story', sha, branch: 'state' } }); SA.toast('Delete ayyindi'); show(); } catch (e) { SA.toast(e.message); } };
  }

  const open = (t) => SA.sheet('🎬 YouTube Robot', '<div id="ytr-box"></div>', (p) => {
    box = p.querySelector('#ytr-box') || p; if (typeof t === 'string') tab = t; show();
    const iv = setInterval(() => { if (!document.body.contains(box)) return clearInterval(iv); if (tab === 'sched') renderSched(); }, 60000);
  });
  const btn = SA.addHeaderButton('🎬', 'YouTube Robot', () => open());
  const place = () => { const m = document.getElementById('bMenu'); if (btn && m && m.nextSibling !== btn) m.after(btn); };
  place(); setTimeout(place, 1500); setTimeout(place, 5000);
  if (!SA.get('shown2', false)) { SA.set('shown2', true); SA.say('🎬 **YouTube Robot** – top lo ☰ pakkana 🎬 tap cheyyandi. ✍️ **Na Stories** lo mee story/prompt rasi video cheyinchandi, 🎞️ **Videos** lo video tap cheste full script vastundi. (`/yt`, `/story`)'); }
  SA.addCommand('yt', 'YouTube robot status: /yt', async () => open('sched'));
  SA.addCommand('ytinfo', 'YouTube robot info + monetization: /ytinfo', async () => open('info'));
  SA.addCommand('story', 'Mee story / prompt tho YouTube video: /story', async () => open('stories'));
})();
