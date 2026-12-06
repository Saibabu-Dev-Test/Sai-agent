// Hamburger menu to list and open all tabs
(function(){
  // Helper to safely get tab elements from the header
  function getTabs(){
    const header = document.querySelector('header');
    if (!header) return [];
    // Try common selectors for tabs
    const selectors = [
      '[role="tab"]',
      '.tab',
      '.nav-item',
      '[data-tab]',
      'button.tab',
      'a.tab',
    ];
    const nodes = [];
    selectors.forEach(sel => {
      SA.$$(header.querySelectorAll(sel)).forEach(el => {
        // avoid duplicates
        if (!nodes.includes(el) && el.textContent.trim()) nodes.push(el);
      });
    });
    return nodes;
  }

  // Add CSS for the sheet buttons (optional styling)
  SA.addCSS(`
    .hamburger-sheet .h-tab {
      display: block;
      width: 100%;
      padding: 0.8rem 1rem;
      margin: 0.2rem 0;
      text-align: left;
      background: var(--bg2);
      color: var(--fg);
      border: 1px solid var(--bd);
      border-radius: 4px;
      font-size: 1rem;
    }
    .hamburger-sheet .h-tab:hover {
      background: var(--acc);
      color: var(--bg);
    }
  `);

  // Header button (hamburger)
  SA.addHeaderButton('☰', 'Hamburger menu', async () => {
    try {
      const tabs = getTabs();
      if (!tabs.length) {
        SA.toast('Tabs levu 😕');
        return;
      }

      // Build sheet HTML
      const html = `
        <div class="hamburger-sheet">
          ${tabs.map((t,i)=>`
            <button class="h-tab" data-idx="${i}">${SA.esc(t.textContent.trim())}</button>
          `).join('')}
        </div>
      `;

      // Open sheet
      SA.sheet('All Tabs', html, panel => {
        // Attach click handlers after sheet mounts
        panel.querySelectorAll('.h-tab').forEach(btn => {
          btn.addEventListener('click', () => {
            const idx = parseInt(btn.dataset.idx,10);
            const orig = tabs[idx];
            if (orig && typeof orig.click === 'function') {
              orig.click();
              SA.toast(`Opened: ${orig.textContent.trim()}`);
            }
          });
        });
      });
    } catch (e) {
      SA.say(`Error in hamburger menu: ${e.message}`);
    }
  });
})();
