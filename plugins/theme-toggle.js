// Theme Toggle Plugin for Sai Agent
// Adds a header button to switch between light and dark themes
// and a /theme command for manual control.

(() => {
  // Default dark theme variables (already used by the app)
  const darkVars = {
    '--bg': '#121212',
    '--bg2': '#1e1e1e',
    '--fg': '#e0e0e0',
    '--mut': '#888888',
    '--bd': '#333333',
    '--acc': '#ff9800',
  };

  // Light theme overrides
  const lightVars = {
    '--bg': '#ffffff',
    '--bg2': '#f5f5f5',
    '--fg': '#212121',
    '--mut': '#555555',
    '--bd': '#cccccc',
    '--acc': '#1976d2',
  };

  // Inject CSS that defines the light overrides when .light class is on <body>
  SA.addCSS(`
    :root { ${Object.entries(darkVars).map(([k, v]) => `${k}: ${v};`).join(' ')} }
    body.light { ${Object.entries(lightVars).map(([k, v]) => `${k}: ${v};`).join(' ')} }
  `);

  // Apply a theme (adds/removes .light on body, stores preference)
  const applyTheme = (theme) => {
    const body = SA.$('body');
    if (!body) return;
    if (theme === 'light') {
      body.classList.add('light');
    } else {
      body.classList.remove('light');
    }
    SA.set('theme', theme);
    // update button tooltip (emoji stays same, we just show toast)
    SA.toast(`Theme set to ${theme}`);
  };

  // Load saved preference or default to dark
  const saved = SA.get('theme', 'dark');
  applyTheme(saved);

  // Header button – toggles theme
  SA.addHeaderButton('🌙', 'Toggle Light/Dark Theme', () => {
    const cur = SA.get('theme', 'dark');
    const next = cur === 'dark' ? 'light' : 'dark';
    applyTheme(next);
  });

  // /theme command
  SA.addCommand('theme', 'Switch theme: /theme light|dark|toggle', async (argText) => {
    try {
      const arg = (argText || '').trim().toLowerCase();
      if (!arg) {
        SA.say('⚙️ Use **/theme light**, **/theme dark** or **/theme toggle**.');
        return;
      }
      if (arg === 'toggle') {
        const cur = SA.get('theme', 'dark');
        applyTheme(cur === 'dark' ? 'light' : 'dark');
        SA.say(`✅ Theme toggled to **${SA.get('theme')}**`);
      } else if (arg === 'light' || arg === 'dark') {
        applyTheme(arg);
        SA.say(`✅ Theme set to **${arg}**`);
      } else {
        SA.say('❌ Invalid option. Use **light**, **dark**, or **toggle**.');
      }
    } catch (e) {
      SA.say(`❗️ Error while changing theme: ${SA.esc(e.message)}`);
    }
  });
})();
