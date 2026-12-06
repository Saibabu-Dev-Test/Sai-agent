// restore-header-fix plugin for Sai Agent
(function () {
  // helper to run async code safely
  const safe = async fn => {
    try { await fn(); } catch (e) {
      SA.say(`Error in restore-header-fix: ${SA.esc(e.message)}`);
    }
  };

  safe(async () => {
    // 1️⃣ Find the main header element
    const header = document.querySelector('header');
    if (!header) return; // nothing to do

    // 2️⃣ Remove any leftover “Jai Shree Ram” text nodes inside the header
    const walker = document.createTreeWalker(header, NodeFilter.SHOW_TEXT, null, false);
    const toRemove = [];
    while (walker.nextNode()) {
      const node = walker.currentNode;
      if (node.nodeValue && /Jai\s*Shree\s*Ram/i.test(node.nodeValue)) {
        toRemove.push(node);
      }
    }
    toRemove.forEach(n => n.parentNode.removeChild(n));

    // 3️⃣ Clear header and mark it as restored
    header.innerHTML = '';
    header.setAttribute('data-plugin-header-restored', 'true');

    // --- Helper to create element with class(es) ---
    const el = (tag, className, attrs = {}) => {
      const e = document.createElement(tag);
      if (className) e.className = className;
      Object.entries(attrs).forEach(([k, v]) => e.setAttribute(k, v));
      return e;
    };

    // --- Left side (hamburger, robot, title+version, green dot) ---
    const leftDiv = el('div', 'header-left');

    const hamburger = el('button', 'hdr-hamburger', {title: 'Menu'});
    hamburger.textContent = '☰';

    const robotImg = el('img', 'hdr-robot', {
      src: 'data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMjQiIGhlaWdodD0iMjQiIHZpZXdCb3g9IjAgMCAxNiAxNiIgZmlsbD0iI2ZmZiI+PHBhdGggZD0iTTggM0M0LjYyIDMgMiA1LjYyIDIgOHY0YzAgMi4yMSAxLjc5IDQuMDEgNCA0LjAxczQuMDEtMS44IDQuMDEtNC4wMVY4YzAtMi4zOC0yLjYyLTUtNi00eiIvPjwvc3ZnPg==',
      alt: 'robot'
    });

    const titleSpan = el('span', 'hdr-title');
    titleSpan.innerHTML = `Sai Agent <span class="hdr-version">v1.0</span>`;

    const statusDot = el('span', 'hdr-status-dot', {title: 'Online'});

    leftDiv.append(hamburger, robotImg, titleSpan, statusDot);
    header.append(leftDiv);

    // --- Right side icons (Todos, Memory, Health) ---
    const rightDiv = el('div', 'header-right');

    const todosBtn = el('button', 'hdr-icon todos', {title: 'Todos'});
    todosBtn.innerHTML = '🗒️<span class="todos-count">0</span>';

    const memoryBtn = el('button', 'hdr-icon memory', {title: 'Memory'});
    memoryBtn.textContent = '🧠';

    const healthBtn = el('button', 'hdr-icon health', {title: 'Health'});
    healthBtn.textContent = '❤️';

    rightDiv.append(todosBtn, memoryBtn, healthBtn);
    header.append(rightDiv);

    // 4️⃣ Add navigation tabs below the header
    const tabsContainer = el('div', 'header-tabs');
    const tabs = [
      {id: 'chat', label: 'Chat'},
      {id: 'my-stories', label: 'My Stories'},
      {id: 'youtube', label: 'YouTube'}
    ];
    tabs.forEach(t => {
      const btn = el('button', 'tab-btn');
      btn.dataset.tab = t.id;
      btn.textContent = t.label;
      btn.addEventListener('click', () => {
        // try to trigger existing navigation element
        const existing = document.querySelector(`[data-nav="${t.id}"]`);
        if (existing) existing.click();
        // visual active state
        tabsContainer.querySelectorAll('.tab-btn')
          .forEach(b => b.classList.toggle('active', b === btn));
      });
      tabsContainer.appendChild(btn);
    });
    // first tab active
    const firstBtn = tabsContainer.querySelector('.tab-btn');
    if (firstBtn) firstBtn.classList.add('active');

    // Insert tabs right after header
    header.parentNode.insertBefore(tabsContainer, header.nextSibling);

    // 5️⃣ Minimal CSS (scoped with data attribute)
    SA.addCSS(`
      header[data-plugin-header-restored] {
        display:flex; justify-content:space-between; align-items:center;
        padding:0.5rem 1rem; background:var(--bg2); color:var(--fg);
        border-bottom:1px solid var(--bd);
      }
      header[data-plugin-header-restored] .header-left,
      header[data-plugin-header-restored] .header-right {
        display:flex; align-items:center; gap:0.5rem;
      }
      .hdr-hamburger { background:none; border:none; font-size:1.4rem; cursor:pointer; color:var(--fg); }
      .hdr-robot { width:24px; height:24px; }
      .hdr-title { font-weight:600; margin-left:0.4rem; }
      .hdr-version { font-size:0.8rem; opacity:0.7; margin-left:0.2rem; }
      .hdr-status-dot { display:inline-block; width:8px; height:8px; border-radius:50%; background:#0f0; margin-left:4px; }
      .hdr-icon { background:none; border:none; font-size:1.2rem; cursor:pointer; color:var(--fg); position:relative; }
      .hdr-icon .todos-count { position:absolute; top:-4px; right:-6px; background:#e33; color:#fff; border-radius:50%; padding:0 4px; font-size:0.7rem; }
      .header-tabs { display:flex; gap:0.5rem; padding:0.4rem 1rem; background:var(--bg); border-bottom:1px solid var(--bd); }
      .header-tabs .tab-btn { background:none; border:none; padding:0.4rem 0.8rem; cursor:pointer; color:var(--mut); }
      .header-tabs .tab-btn.active { color:var(--acc); border-bottom:2px solid var(--acc); }
    `);

    // 6️⃣ Remove any stray top‑button added by other plugins
    const topBtn = document.querySelector('#top-button, .top-button');
    if (topBtn) topBtn.remove();

    // 7️⃣ Sync version number if stored in SA storage
    const storedVer = SA.get('sai-version');
    if (storedVer) {
      const verEl = titleSpan.querySelector('.hdr-version');
      if (verEl) verEl.textContent = `v${storedVer}`;
    }
  });
})();
