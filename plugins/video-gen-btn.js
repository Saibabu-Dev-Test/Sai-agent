// video-gen-btn plugin – adds a 🎬 button to the top bar for quick video generation (placeholder)

(function() {
  // Add a header button with an emoji and tooltip
  SA.addHeaderButton('🎬', 'Video Generation', async () => {
    try {
      // Ask the user what kind of video they want
      const prompt = await SA.ask('Enter video description (placeholder video will be shown)');
      if (!prompt) return; // user cancelled

      // Placeholder video URL (free sample video)
      const videoUrl = 'https://sample-videos.com/video123/mp4/720/big_buck_bunny_720p_1mb.mp4';

      // Show the video in a bottom sheet with the user's prompt as caption
      SA.sheet(
        'Generated Video',
        `
        <div style="text-align:center; padding:1rem;">
          <video controls style="max-width:100%; height:auto;" src="${SA.esc(videoUrl)}"></video>
          <p style="margin-top:0.5rem; color:var(--fg);">${SA.esc(prompt)}</p>
        </div>
        `,
        // onMount (optional) – focus the video element
        panelEl => {
          const vid = panelEl.querySelector('video');
          if (vid) vid.focus();
        }
      );
    } catch (e) {
      // Friendly Tenglish error message
      SA.say('Video generation lo error: ' + SA.esc(e.message));
    }
  });
})();
