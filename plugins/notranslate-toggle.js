// notranslate-toggle plugin
// injects <meta name="google" content="notranslate"> when enabled
// provides a toggle via header button and /notranslate command

(function () {
  const KEY = "notranslate_enabled";

  // read saved setting, default true
  let enabled = SA.get(KEY, true);

  // ensure meta tag exists or removed based on `enabled`
  function updateMeta() {
    try {
      const existing = document.querySelector('meta[name="google"][content="notranslate"]');
      if (enabled) {
        if (!existing) {
          const meta = document.createElement("meta");
          meta.name = "google";
          meta.content = "notranslate";
          document.head.appendChild(meta);
        }
      } else {
        if (existing) existing.remove();
      }
    } catch (e) {
      SA.toast("Meta tag update lo error: " + e.message);
    }
  }

  // toggle the setting
  function toggle() {
    enabled = !enabled;
    SA.set(KEY, enabled);
    updateMeta();
    SA.toast(`Notranslate ${enabled ? "ON" : "OFF"} ✅`);
  }

  // initial injection
  updateMeta();

  // header button
  SA.addHeaderButton("🌐", "Notranslate toggle", toggle);

  // command: /notranslate on|off|toggle
  SA.addCommand(
    "notranslate",
    "Toggle notranslate meta tag (on/off/toggle)",
    async (arg) => {
      try {
        const a = arg.trim().toLowerCase();
        if (a === "on") {
          enabled = true;
        } else if (a === "off") {
          enabled = false;
        } else {
          // toggle for any other input
          enabled = !enabled;
        }
        SA.set(KEY, enabled);
        updateMeta();
        SA.say(`Notranslate is now **${enabled ? "ON" : "OFF"}**`);
      } catch (e) {
        SA.say(`Error in /notranslate: ${e.message}`);
      }
    }
  );

  // optional: expose in settings panel if SA.settings exists
  if (typeof SA.settings === "function") {
    try {
      const panel = SA.settings();
      // assume panel is a DOM element where we can append our UI
      const container = document.createElement("div");
      container.style.margin = "0.5rem 0";
      const label = document.createElement("label");
      label.style.display = "flex";
      label.style.alignItems = "center";
      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.checked = enabled;
      checkbox.onchange = () => {
        enabled = checkbox.checked;
        SA.set(KEY, enabled);
        updateMeta();
        SA.toast(`Notranslate ${enabled ? "ON" : "OFF"} via settings`);
      };
      label.appendChild(checkbox);
      label.appendChild(document.createTextNode(" Notranslate (stop Chrome translate)"));
      container.appendChild(label);
      panel.appendChild(container);
    } catch (e) {
      // ignore if settings UI not supported
    }
  }
})();
