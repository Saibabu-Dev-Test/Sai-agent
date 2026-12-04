// auto-refresh-gen plugin
// After a reply that contains an image or video markdown, force UI rerender.

(function(){
  try{
    // flag for verification
    window.__autoRefreshGen = true;

    // helper to detect image or video markdown in a text
    const hasMedia = (txt) => {
      // markdown image: ![alt](url)
      if (/\!\[.*?\]\(.*?\)/.test(txt)) return true;
      // simple video tag or markdown link to video (e.g., .mp4)
      if (/<video[\s>]/i.test(txt)) return true;
      if (/\bhttps?:\/\/\S+\.(mp4|webm|ogg)\b/i.test(txt)) return true;
      return false;
    };

    // Hook after every assistant reply
    SA.onReply((replyText) => {
      try{
        if (hasMedia(replyText)) {
          // slight delay to let any async image fetch settle
          setTimeout(() => {
            // Force UI to refresh/render new media
            SA.rerender();
          }, 300);
        }
      }catch(e){
        SA.say(`⚠️ Auto‑refresh error: ${SA.esc(e.message)}`);
      }
    });
  }catch(e){
    SA.say(`⚠️ Auto‑refresh plugin init error: ${SA.esc(e.message)}`);
  }
})();
