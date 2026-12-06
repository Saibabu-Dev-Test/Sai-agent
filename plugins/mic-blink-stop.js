(() => {
  try {
    const style = document.createElement('style');
    style.dataset.plugin = 'mic-blink-stop';
    style.textContent = `
      /* Stop mic blinking */
      #mic, .mic, .mic-icon, .mic-btn, button[aria-label*="mic"] {
        animation: none !important;
        background: none !important;
        box-shadow: none !important;
      }
    `;
    document.head.append(style);
  } catch (e) {
    SA.say('Mic blink stop error: ' + e.message);
  }
})();
