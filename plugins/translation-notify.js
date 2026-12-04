// translation-notify plugin
// Shows a toast on app start saying that translation is disabled.

(function () {
  // Helper to show a friendly toast, wrapped in try/catch
  function notify() {
    try {
      // You can customize the message here
      SA.toast("🔕 Translation disabled");
    } catch (err) {
      // If something goes wrong, show a fallback message in chat
      SA.say(`⚠️ Notification error: ${SA.esc(err.message)}`);
    }
  }

  // Run immediately on plugin load (app start)
  notify();

  // Optional: expose a command to re‑show the notice if user wants
  SA.addCommand(
    "transnotify",
    "Shows the translation‑disabled notification again",
    async (arg) => {
      notify();
    }
  );
})();
