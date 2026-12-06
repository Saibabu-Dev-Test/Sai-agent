// Plugin: replace-strings-newchat-greeting
(function(){
  // Helper: replace text in all text nodes
  function replaceText(node, from, to){
    if(node.nodeType===Node.TEXT_NODE){
      if(node.nodeValue.includes(from)){
        node.nodeValue = node.nodeValue.split(from).join(to);
      }
    }else{
      for(let child=node.firstChild; child; child=child.nextSibling){
        replaceText(child, from, to);
      }
    }
  }

  // 1. Replace “naa stories” with “my stories” everywhere
  try{
    replaceText(document.body, 'naa stories', 'my stories');
    replaceText(document.body, 'Na Stories', 'My Stories'); // also capitalized version
  }catch(e){
    SA.say('Error replace stories: '+e);
  }

  // 2. Add “New Chat” section/button in chat list
  try{
    const msgs = document.getElementById('msgs');
    if(msgs){
      const container = document.createElement('div');
      container.style.padding='8px';
      container.style.borderBottom='1px solid var(--bd)';
      container.style.background='var(--bg2)';
      const btn = document.createElement('button');
      btn.textContent='New Chat';
      btn.className='new-chat-btn';
      btn.style.padding='6px 12px';
      btn.style.border='none';
      btn.style.borderRadius='4px';
      btn.style.background='var(--acc)';
      btn.style.color='var(--fg)';
      btn.style.cursor='pointer';
      btn.onclick = async ()=>{
        // clear UI
        msgs.innerHTML = '';
        // clear stored chat (if any)
        SA.set('chatHistory', []); // generic key; plugins may use different storage
        // force re-render / reset internal chat array
        if(typeof SA.rerender==='function') SA.rerender();
        SA.say('🗑️ New chat started');
      };
      container.appendChild(btn);
      // Insert at top of chat list
      msgs.insertBefore(container, msgs.firstChild);
    }
  }catch(e){
    SA.say('Error adding New Chat button: '+e);
  }

  // 3. Set daily launch greeting to “Jai Shree Ram”
  try{
    // Find element that likely holds the greeting (common classes/ids)
    const possible = document.querySelectorAll('header, .greeting, .welcome, .daily-greeting');
    let changed = false;
    possible.forEach(el=>{
      if(el && el.innerText && el.innerText.trim()){
        // replace any existing greeting text
        el.innerText = el.innerText.replace(/.*welcome.*/i, 'Jai Shree Ram');
        // if still generic, just set it
        if(!/Jai Shree Ram/.test(el.innerText)){
          el.innerText = 'Jai Shree Ram';
        }
        changed = true;
      }
    });
    // fallback: prepend a banner if none found
    if(!changed){
      const banner = document.createElement('div');
      banner.textContent='Jai Shree Ram';
      banner.style.padding='8px';
      banner.style.textAlign='center';
      banner.style.background='var(--bg2)';
      banner.style.color='var(--fg)';
      document.body.insertBefore(banner, document.body.firstChild);
    }
  }catch(e){
    SA.say('Error setting greeting: '+e);
  }
})();
