// restore-header plugin for Sai Agent
(function () {
  // helper to safely run async code
  const safe = async (fn) => {
    try { await fn(); } catch (e) {
      SA.say(`Error in restore-header: ${SA.esc(e.message)}`);
    }
  };

  safe(async () => {
    // 1️⃣ Find the top header bar (exact selector given by platform)
    const header = document.querySelector('header');
    if (!header) return; // nothing to do

    // 2️⃣ Remove any stray "Jai Shree Ram" texts left by previous plugins
    const walker = document.createTreeWalker(header, NodeFilter.SHOW_TEXT, null, false);
    const nodesToRemove = [];
    while (walker.nextNode()) {
      const node = walker.currentNode;
      if (node.nodeValue && /Jai\s*Shree\s*Ram/i.test(node.nodeValue)) {
        nodesToRemove.push(node);
      }
    }
    nodesToRemove.forEach(n => n.parentNode.removeChild(n));

    // 3️⃣ Clear existing header content and rebuild original layout
    header.innerHTML = '';
    header.setAttribute('data-plugin-header-restored', 'true');

    // --- left part (hamburger, robot, title, version, status dot) ---
    const leftDiv = SA.$('<div class="header-left"></div>');
    const hamburger = SA.$('<button class="hdr-hamburger" title="Menu">☰</button>');
    const robotImg = SA.$('<img class="hdr-robot" src="data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMjQiIGhlaWdodD0iMjQiIHZpZXdCb3g9IjAgMCAxNiAxNiIgZmlsbD0iI2ZmZiI+PHBhdGggZD0iTTggM0M0LjYyIDMgMiA1LjYyIDIgOHY0YzAgMi4yMSAxLjc5IDQuMDEgNCA0LjAxczQuMDEtMS44IDQuMDEtNC4wMVY4YzAtMi4zOC0yLjYyLTUtNi00eiIvPjwvc3ZnPg==" alt="robot">');
    const titleSpan = SA.$('<span class="hdr-title">Sai Agent <span class="hdr-version">v1.0</span></span>');
    const statusDot = SA.$('<span class="hdr-status-dot" title="Online"></span>');

    leftDiv.append(hamburger, robotImg, titleSpan, statusDot);
    header.append(leftDiv);

    // --- right icons (Todos, Memory, Health) ---
    const rightDiv = SA.$('<div class="header-right"></div>');
    const todosBtn = SA.$('<button class="hdr-icon todos" title="Todos">🗒️<span class="todos-count">0</span></button>');
    const memoryBtn = SA.$('<button class="hdr-icon memory" title="Memory">🧠</button>');
    const healthBtn = SA.$('<button class="hdr-icon health" title="Health">❤️</button>');
    rightDiv.append(todosBtn, memoryBtn, healthBtn);
    header.append(rightDiv);

    // 4️⃣ Add navigation tabs below the header
    const tabsContainer = SA.$('<div class="header-tabs"></div>');
    const tabs = [
      {id: 'chat', label: 'Chat'},
      {id: 'my-stories', label: 'My Stories'},
      {id: 'youtube', label: 'YouTube'}
    ];
    tabs.forEach(t => {
      const btn = SA.$(`<button class="tab-btn" data-tab="${t.id}">${t.label}</button>`);
      // simple click handler – you can replace with real navigation if needed
      btn.addEventListener('click', () => {
        // try to trigger existing navigation if it exists
        const existing = document.querySelector(`[data-nav="${t.id}"]`);
        if (existing) existing.click();
        // otherwise just mark active visually
        tabsContainer.querySelectorAll('.tab-btn').forEach(b => b.classList.toggle('active', b===btn));
      });
      tabsContainer.append(btn);
    });
    // mark first tab active by default
    tabsContainer.querySelector('.tab-btn').classList.add('active');
    header.parentNode.insertBefore(tabsContainer, header.nextSibling);

    // 5️⃣ Add minimal CSS for the rebuilt header (scoped with data attribute)
    SA.addCSS(`
      header[data-plugin-header-restored] {
        display:flex; justify-content:space-between; align-items:center;
        padding:0.5rem 1rem; background:var(--bg2); color:var(--fg);
        border-bottom:1px solid var(--bd);
      }
      header[data-plugin-header-restored] .header-left,
      header[data-plugin-header-restored] .header-right { display:flex; align-items:center; gap:0.5rem; }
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

    // 6️⃣ Clean up any leftover top‑button added by greeting-remove-topbutton plugin
    const topBtn = document.querySelector('#top-button, .top-button');
    if (topBtn) topBtn.remove();

    // 7️⃣ Optional: keep version number in sync if stored elsewhere
    const storedVer = SA.get('sai-version');
    if (storedVer) titleSpan.querySelector('.hdr-version').textContent = `v${storedVer}`;
  });
})();
