// reply-button-per-message plugin
(function(){
  // Add minimal CSS for the reply button
  SA.addCSS(`
    .reply-btn {
      font-size: 0.9em;
      margin-left: 6px;
      background: transparent;
      border: none;
      color: var(--acc);
      cursor: pointer;
      opacity: 0.7;
    }
    .reply-btn:hover {
      opacity: 1;
    }
    .msg .reply-btn {
      float: right;
    }
  `);

  // Function to attach a reply button to a message element
  function attachReplyBtn(el, msg){
    // avoid duplicate buttons
    if (el.querySelector('.reply-btn')) return;
    const btn = document.createElement('button');
    btn.className = 'reply-btn';
    btn.title = 'Reply';
    btn.textContent = '↩️';
    btn.onclick = (e)=>{
      e.stopPropagation(); // prevent bubble click actions
      const inp = SA.input();
      // Pre‑fill input with quoted original message
      inp.value = `> ${msg.content}\n`;
      inp.focus();
    };
    // Append button at the end of the bubble
    el.appendChild(btn);
  }

  // Hook that runs for every existing and future message bubble
  SA.onMessage((el, msg)=>{
    try{
      if (el && el.classList && el.classList.contains('msg')) {
        attachReplyBtn(el, msg);
      }
    }catch(err){
      SA.say(`Reply button error: ${SA.esc(err.message)}`);
    }
  });
})();
