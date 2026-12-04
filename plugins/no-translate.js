// no-translate plugin for Sai Agent
// Adds <meta name="google" content="notranslate"> and sets translate="no" class="notranslate"
// on <html> and <body> to stop Chrome's translate popup.

(function () {
  // Helper: inject meta tag if missing
  function ensureMeta() {
    const existing = document.head.querySelector('meta[name="google"][content="notranslate"]');
    if (!existing) {
      const meta = document.createElement('meta');
      meta.name = 'google';
      meta.content = 'notranslate';
      document.head.appendChild(meta);
    }
  }

  // Helper: set attributes on html & body
  function setAttrs() {
    const html = document.documentElement;
    const body = document.body;
    html.setAttribute('translate', 'no');
    html.classList.add('notranslate');
    body.setAttribute('translate', 'no');
    body.classList.add('notranslate');
  }

  // Main routine – runs once and can be re‑run via command/button
  async function applyNoTranslate() {
    try {
      ensureMeta();
      setAttrs();
      SA.set('noTranslateEnabled', true);
      SA.say('✅ Chrome translate disabled – meta & attributes added.');
    } catch (e) {
      console.error(e);
      SA.say('❌ Error while disabling translate: ' + SA.esc(e.message));
    }
  }

  // Register command: /no-translate
  SA.addCommand('no-translate', 'Chrome translate popup block cheyyadaniki meta & attributes add chestundi', async (arg) => {
    await applyNoTranslate();
  });

  // Header button (emoji 🚫)
  SA.addHeaderButton('🚫', 'Disable Chrome Translate', () => {
    applyNoTranslate();
  });

  // Auto‑apply on first load if not already done
  if (!SA.get('noTranslateEnabled', false)) {
    // small delay to ensure <head> is ready
    setTimeout(applyNoTranslate, 100);
  }

  // Optional: keep attributes in sync if page dynamically changes
  // (e.g., SPA navigation). Observe mutations on <html>.
  const observer = new MutationObserver(() => {
    if (SA.get('noTranslateEnabled', false)) {
      setAttrs(); // re‑apply just in case
    }
  });
  observer.observe(document.documentElement, { attributes: true, childList: false, subtree: false });
})();
