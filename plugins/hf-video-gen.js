// hf-video-gen plugin
// Adds a 🎬 button that uses a free Hugging Face token to generate videos via the
// "stabilityai/stable-video-diffusion-img2vid" model.

(async () => {
  const PLUGIN_ID = 'hf-video-gen';
  const MODEL_ID = 'stabilityai/stable-video-diffusion-img2vid';
  const API_URL = `https://api-inference.huggingface.co/models/${MODEL_ID}`;

  // Helper: get stored token or ask user for one
  async function getToken() {
    let token = SA.get('hf_token', null);
    if (!token) {
      token = await SA.ask(
        'Enter your free Hugging Face token (you can get one from https://huggingface.co/settings/tokens).'
      );
      if (!token) throw new Error('Token required for video generation.');
      SA.set('hf_token', token);
    }
    return token;
  }

  // Helper: call HF inference API
  async function generateVideo(prompt, token) {
    const resp = await fetch(API_URL, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: 'application/json',
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ inputs: prompt }),
    });

    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}));
      throw new Error(err.error || `HF API error ${resp.status}`);
    }

    // The API returns a binary video (mp4) as octet-stream
    const blob = await resp.blob();
    return URL.createObjectURL(blob);
  }

  // Main click handler
  async function onClick() {
    try {
      const prompt = await SA.ask('Enter video description (English/Telugu).');
      if (!prompt) return;

      const token = await getToken();

      SA.toast('Generating video… ⏳');
      const videoURL = await generateVideo(prompt, token);
      SA.toast('Video ready! 🎉');

      // Insert video into chat (HTML inside markdown works)
      const md = `<video controls autoplay style="max-width:100%;border-radius:8px;">
                    <source src="${videoURL}" type="video/mp4">
                    Your browser does not support the video tag.
                  </video>`;
      SA.say(md);
    } catch (e) {
      SA.say(`❌ Error: ${SA.esc(e.message)}`);
    }
  }

  // Add header button with a data attribute for verification
  SA.addHeaderButton('🎬', 'Video Generation', onClick);
  // Tag the button for VERIFY (the platform adds a <button> element)
  // We'll wait a tick to ensure the button exists, then set attribute.
  setTimeout(() => {
    const btn = document.querySelector('header button[title="Video Generation"]');
    if (btn) btn.dataset.plugin = PLUGIN_ID;
  }, 0);
})();
