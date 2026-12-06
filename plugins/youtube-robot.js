// YouTube Robot tab: Sai Agent YouTube robot em chestundo live ga chupistundi (schedule, status, live run, uploaded videos)
(() => {
  const R = 'Saibabu-Dev-Test/Sai-agent';
  const RAW = 'https://raw.githubusercontent.com/' + R + '/state/';
  const JOBS = [['long0', '07:00', 'Long video (facts/tech)'], ['short0', '09:00', 'Short: Ramayanam (animated)'], ['short1', '12:00', 'Short: India trending'],
    ['short2', '15:00', 'Short: World trending'], ['short3', '18:00', 'Short: World trending'], ['long1', '19:00', 'Long video (facts/tech)'],
    ['film0', '20:00', 'Short film (animated)'], ['series0', '20:30', 'Series episode (animated)'], ['short4', '21:00', 'Short: Mahabharatam (animated)'], ['short5', '22:00', 'Short: Bhagavad Gita (animated)']];
  SA.addCSS(`.ytr{font-size:14px}.ytr h4{margin:12px 0 6px}.ytr .row{display:flex;gap:8px;align-items:center;padding:6px 0;border-bottom:1px solid var(--bd)}
  .ytr .t{width:48px;color:var(--mut)}.ytr .s{margin-left:auto}.ytr a{color:var(--acc)}.ytr .live{padding:8px;border:1px solid var(--acc);border-radius:10px;margin:6px 0}
  .ytr button{background:var(--bg2);color:var(--fg);border:1px solid var(--bd);border-radius:8px;padding:6px 10px}`);
  const ist = () => new Date(Date.now() + 19800000);
  const j = async (u) => { const r = await fetch(u + (u.includes('?') ? '&' : '?') + 't=' + Date.now(), { cache: 'no-store' }); if (!r.ok) throw new Error(r.status); return r.json(); };
  const ago = (s) => { const m = Math.round((Date.now() - new Date(s)) / 60000); return m < 60 ? m + ' min mundu' : Math.round(m / 60) + ' gantala mundu'; };
  async function render(el) {
    el.innerHTML = '<div class="ytr">Loading...</div>';
    const today = ist().toISOString().slice(0, 10), now = ist().toISOString().slice(11, 16);
    let done = {}, vids = [], runs = [];
    try { done = await j(RAW + 'done.json'); } catch (_) {}
    try { vids = await j(RAW + 'videos.json'); } catch (_) {}
    try { runs = (await j('https://api.github.com/repos/' + R + '/actions/workflows/youtube-auto.yml/runs?per_page=10')).workflow_runs || []; } catch (_) {}
    const d = done[today] || [];
    const live = runs.find((r) => r.status !== 'completed');
    let h = '<div class="ytr"><button id="ytr-ref">🔄 Refresh</button>';
    h += live ? `<div class="live">🟢 <b>Ippudu pani chestondi</b> (start ${ago(live.created_at)})<br><a href="${live.html_url}" target="_blank">Live steps chudu →</a></div>` : '<div class="live">⏸️ Ippudu emi run avvatledu (prati 15 min ki check chestundi)</div>';
    h += `<h4>Ivvala schedule (${today}, IST)</h4>`;
    for (const [k, t, name] of JOBS) {
      const v = vids.filter((x) => x.day === today && x.key === k).pop();
      const fails = d.filter((x) => x === 'fail:' + k).length;
      const st = d.includes(k) ? (v ? `<a href="${v.url}" target="_blank">✅ Upload ayyindi</a>` : '✅ Done') : fails >= 3 ? '❌ Fail (3 sarlu)' : fails ? `⚠️ Fail ${fails}, malli try` : (live && t <= now && !d.includes(k)) ? '⏳ Tayaravutondi' : t <= now ? '🕒 Queue lo' : '⌛ ' + t + ' ki';
      h += `<div class="row"><span class="t">${t}</span><span>${SA.esc(name)}</span><span class="s">${st}</span></div>`;
    }
    h += '<h4>Recent uploads</h4>';
    h += vids.length ? vids.slice(-12).reverse().map((v) => `<div class="row"><span class="t">${(v.time || '').slice(11, 16)}</span><span>${SA.esc(v.title || v.key)}</span><a class="s" href="${v.url}" target="_blank">▶️</a></div>`).join('') : '<div class="row">Inka list ledu (next upload nundi kanipistundi)</div>';
    h += '<h4>Recent runs</h4>' + runs.slice(0, 6).map((r) => `<div class="row"><span>${r.status === 'completed' ? (r.conclusion === 'success' ? '✅' : '❌') : '🟢'}</span><span>${ago(r.created_at)}</span><a class="s" href="${r.html_url}" target="_blank">Log →</a></div>`).join('');
    h += '</div>';
    el.innerHTML = h;
    const b = el.querySelector('#ytr-ref'); if (b) b.onclick = () => render(el);
  }
  const open = () => SA.sheet('🎬 YouTube Robot', '<div id="ytr-box"></div>', (p) => { const el = p.querySelector('#ytr-box') || p; render(el); const iv = setInterval(() => { if (!document.body.contains(el)) return clearInterval(iv); render(el); }, 60000); });
  const btn = SA.addHeaderButton('🎬', 'YouTube Robot', open);
  // first place in the top bar (right after ☰) so it is visible without scrolling
  const place = () => { const m = document.getElementById('bMenu'); if (btn && m && m.nextSibling !== btn) m.after(btn); };
  place(); setTimeout(place, 1500); setTimeout(place, 5000);
  if (!SA.get('shown', false)) { SA.set('shown', true); SA.say('🎬 **YouTube Robot tab ready** – top lo ☰ pakkana 🎬 tap cheyyandi (leda `/yt` type cheyyandi).'); }
  SA.addCommand('yt', 'YouTube robot status: /yt', async () => open());
})();
