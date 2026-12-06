// Greeting & top button removal plugin
(function(){
  try{
    // 1. Remove the first button in the header (commonly the theme‑toggle button)
    const header = document.querySelector('header');
    if(header){
      const topBtn = header.querySelector('button');
      if(topBtn) topBtn.remove();
    }

    // 2. Add a styled greeting banner to the opening screen
    const greeting = document.createElement('div');
    greeting.className = 'jai-greeting';
    greeting.textContent = 'Jai Shree Ram';
    // Insert just above the chat list
    const msgs = document.getElementById('msgs');
    if(msgs && msgs.parentNode){
      msgs.parentNode.insertBefore(greeting, msgs);
    }

    // 3. Add CSS for the greeting banner (uses app theme vars)
    SA.addCSS(`
      .jai-greeting{
        padding:0.8rem 0;
        text-align:center;
        font-size:1.2rem;
        font-weight:600;
        color:var(--fg);
        background:var(--bg2);
        border-bottom:1px solid var(--bd);
      }
    `);
  }catch(e){
    SA.say('Error: greeting plugin lo problem – '+SA.esc(e.message));
  }
})();
