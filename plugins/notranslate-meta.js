// notranslate-meta plugin for Sai Agent
// suppresses Chrome translate banner by injecting <meta name="google" content="notranslate">

(function () {
  // Helper: create or remove the meta tag
  const META_NAME = 'google';
  const META_CONTENT = 'notranslate';
  const META_ID = 'sai-notranslate-meta';

  function createMeta() {
    const meta = document.createElement('meta');
    meta.id = META_ID;
    meta.name = META_NAME;
    meta.content = META_CONTENT;
    return meta;
  }

  function ensureMeta() {
    // If meta already exists, do nothing
    if (document.getElementById(META_ID)) return;
    const meta = createMeta();
    document.head.appendChild(meta);
  }

  function removeMeta() {
    const meta = document.getElementById(META_ID);
    if (meta) meta.remove();
  }

  // Load saved state (default: enabled)
  let enabled = SA.get('notranslateEnabled', true);

  // Apply on start
  try {
    if (enabled) ensureMeta();
    SA.say(`🔧 Notranslate meta ${enabled ? 'enabled' : 'disabled'} (auto‑loaded).`);
  } catch (e) {
    SA.say(`❗️Error setting notranslate meta: ${e.message}`);
  }

  // Command to toggle
  SA.addCommand('notranslate', 'Toggle google notranslate meta tag', async (arg) => {
    try {
      enabled = !enabled;
      SA.set('notranslateEnabled', enabled);
      if (enabled) {
        ensureMeta();
        SA.say('✅ Notranslate meta **added**. Translation banner will not appear.');
      } else {
        removeMeta();
        SA.say('🚫 Notranslate meta **removed**. Translation banner may appear.');
      }
    } catch (err) {
      SA.say(`❗️Failed to toggle notranslate: ${err.message}`);
    }
  });

  // Header button for quick toggle
  SA.addHeaderButton('🌐', 'Toggle Notranslate', async () => {
    // Reuse the command logic
    await SA.ask('/notranslate'); // just to trigger UI feedback (no prompt needed)
    // Actually call the same toggle code directly
    try {
      enabled = !enabled;
      SA.set('notranslateEnabled', enabled);
      if (enabled) {
        ensureMeta();
        SA.toast('Notranslate ON');
      } else {
        removeMeta();
        SA.toast('Notranslate OFF');
      }
    } catch (e) {
      SA.toast('Error toggling notranslate');
    }
  });
})();
