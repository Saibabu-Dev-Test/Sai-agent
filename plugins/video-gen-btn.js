// Video Generation Button Plugin for Sai Agent
// Adds a 🎥 button to the header that opens a sheet to generate a free video link.

(function(){
  // Add header button
  SA.addHeaderButton('🎥', 'Free Video', onVideoButtonClick);

  // After button is added, tag it for verification
  setTimeout(() => {
    const btn = document.querySelector('button[title="Free Video"]');
    if (btn) btn.dataset.plugin = 'video-gen-btn';
  }, 0);

  // Click handler: open bottom sheet with prompt UI
  function onVideoButtonClick() {
    SA.sheet(
      'Free Video Generation',
      `
        <div style="padding:1rem;">
          <textarea id="vgPrompt" placeholder="Enter video description..." style="width:100%;height:80px;margin-bottom:8px;"></textarea>
          <br/>
          <button id="vgGenerate" style="padding:6px 12px;">Generate</button>
        </div>
      `,
      initSheet
    );
  }

  // Initialize sheet UI
  function initSheet(panel) {
    const btn = panel.querySelector('#vgGenerate');
    const txt = panel.querySelector('#vgPrompt');

    btn.onclick = async () => {
      const prompt = txt.value.trim();
      if (!prompt) {
        SA.toast('Prompt empty');
        return;
      }
      try {
        SA.toast('Generating video...');
        // Ask the AI to give a direct free video URL
        const reply = await SA.ask(
          `Give me a direct link to a free short video (max 30 seconds) that matches the description: "${prompt}". 
Return ONLY the URL, no extra text.`,
          `You are a helpful assistant that only returns a free video URL.`
        );
        const url = reply.trim();
        // Show video in chat
        SA.say(`
**Generated Video:**  

<video controls src="${SA.esc(url)}" style="max-width:100%;"></video>
        `);
      } catch (e) {
        SA.say('Error generating video: ' + SA.esc(e.message));
      }
    };
  }

  // Optional minimal CSS (makes button a bit nicer)
  SA.addCSS(`
    button[data-plugin="video-gen-btn"] {
      font-size: 1.2rem;
    }
  `);
})();
