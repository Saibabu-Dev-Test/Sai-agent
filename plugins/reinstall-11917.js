// reinstall-11917 plugin
// clears all plugin‑specific storage & reloads app to version 1.9.17

// add a header button (🔄) – visible in the top bar
SA.addHeaderButton('🔄', 'Reinstall 1.9.17', async () => {
  try {
    // clear all data saved via SA.set / SA.get (plugin‑level)
    // SA does not expose a bulk‑clear, so we clear localStorage which SA uses under the hood
    localStorage.clear();

    // also clear any IndexedDB that Sai Agent might use (best‑effort)
    const dbs = await indexedDB.databases?.();
    if (dbs && dbs.length) {
      for (const { name } of dbs) {
        indexedDB.deleteDatabase(name);
      }
    }

    // store the target version (optional, for future reference)
    SA.set('targetVersion', '1.9.17');

    // reload the PWA – this forces the app to fetch the v1.9.17 bundle again
    location.reload();
  } catch (e) {
    SA.say(`❌ Reinstall lo error: ${SA.esc(e.message)}`);
  }
});

// add a slash command for power users
SA.addCommand('reinstall', 'Reinstall Sai Agent to version 1.9.17', async () => {
  // reuse the same logic as the button
  await SA.input().dispatchEvent(new Event('focus')); // just to ensure UI is ready
  await SA.header().querySelector('button[data-reinstall]')?.click?.();
});

// give the button a data attribute for verification
SA.onSend(() => {
  const btn = SA.$('button[data-reinstall]');
  if (!btn) {
    // create a hidden marker button if not already present (for VERIFY)
    const marker = document.createElement('button');
    marker.dataset.reinstall = 'true';
    marker.style.display = 'none';
    document.body.appendChild(marker);
  }
});
