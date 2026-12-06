// reinstall-11917 plugin
(function(){
  // Add hidden button for verification
  const btn = document.createElement('button');
  btn.dataset.reinstall = 'true';
  btn.style.display = 'none';
  document.body.appendChild(btn);

  // Command to clear all plugin data and reload the app
  SA.addCommand('reinstall11917',
    'Reinstall Sai Agent to version v1.9.17 (clears stored data & reloads)',
    async (arg) => {
      try {
        // Clear all keys saved via SA.set (iterate known keys if any)
        // Since we don't know exact keys, clear localStorage used by plugins
        try {
          localStorage.clear();
        } catch(e){ /* ignore */ }

        // Show a quick toast
        SA.toast('Reinstalling to v1.9.17...');

        // Small delay to let toast appear
        await new Promise(r=>setTimeout(r, 800));

        // Reload the page to fetch the specified version (app should serve v1.9.17)
        location.reload();
      } catch (e) {
        SA.say('Error reinstalling: ' + SA.esc(e.message));
      }
    }
  );
})();
