// top-bar-sai-agent plugin
(function(){
  try{
    // Find the existing top bar (header)
    const header = document.querySelector('header');
    if(!header) return;

    // Create container for title, version and tabs
    const container = document.createElement('div');
    container.className = 'sai-custom-header';
    container.innerHTML = `
      <div class="sai-left">
        <span class="sai-title">Sai Agent</span>
        <span class="sai-version">v1.0</span>
      </div>
      <div class="sai-tabs"></div>
    `;

    // Clone any existing tab elements (common classes)
    const tabSources = document.querySelectorAll('.tab, .tabs, .nav-tab, .tab-item');
    const tabsWrapper = container.querySelector('.sai-tabs');
    tabSources.forEach(tab => {
      // clone the whole tab element (keep events? not needed for static UI)
      const clone = tab.cloneNode(true);
      tabsWrapper.appendChild(clone);
    });

    // Insert our custom header at the very top of the existing header
    header.prepend(container);

    // Add styling (uses app theme variables)
    SA.addCSS(`
      .sai-custom-header{
        display:flex;
        align-items:center;
        justify-content:space-between;
        padding:4px 12px;
        background:var(--bg2);
        color:var(--fg);
        border-bottom:1px solid var(--bd);
        font-size:14px;
        gap:12px;
      }
      .sai-custom-header .sai-left{
        display:flex;
        align-items:center;
        gap:6px;
      }
      .sai-custom-header .sai-title{
        font-weight:bold;
      }
      .sai-custom-header .sai-version{
        opacity:0.6;
        font-size:0.9em;
      }
      .sai-custom-header .sai-tabs{
        display:flex;
        gap:8px;
      }
      .sai-custom-header .sai-tabs > *{
        cursor:pointer;
      }
    `);
  }catch(err){
    SA.say('Error adding top bar: '+ (err && err.message ? err.message : err));
  }
})();
