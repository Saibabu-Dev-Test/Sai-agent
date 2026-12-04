// msg-tools plugin for Sai Agent
(function () {
  // avoid double init
  if (document.querySelector('button[data-plugin-msg-tools]')) return;

  // ---------- CSS ----------
  SA.addCSS(`
    /* container for per‑message tool buttons */
    .msg-tools-container {
      position: absolute;
      top: 4px;
      right: 4px;
      display: flex;
      gap: 4px;
      opacity: 0.7;
      z-index: 10;
    }
    .msg-tools-container button {
      background: var(--bg2);
      border: 1px solid var(--bd);
      color: var(--fg);
      font-size: 0.9rem;
      padding: 2px 4px;
      border-radius: 3px;
      cursor: pointer;
    }
    .msg-tools-container button:hover {
      background: var(--acc);
      color: var(--bg);
    }
    .msg-tools-enabled .chat-message,
    .msg-tools-enabled .message,
    .msg-tools-enabled .msg {
      position: relative; /* needed for absolute button container */
    }
    .msg-selected {
      outline: 2px solid var(--acc);
    }
  `);

  // ---------- Helper Functions ----------
  const getMessageElements = () => {
    // try common selectors used by Sai Agent
    return Array.from(
      document.querySelectorAll('.chat-message, .message, .msg')
    );
  };

  const createToolButton = (icon, title, onClick) => {
    const btn = document.createElement('button');
    btn.textContent = icon;
    btn.title = title;
    btn.type = 'button';
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      e.preventDefault();
      onClick();
    });
    return btn;
  };

  const addToolsToMessage = (msgEl) => {
    if (msgEl.dataset.msgToolsAdded) return; // already processed
    msgEl.dataset.msgToolsAdded = '1';

    const text = msgEl.innerText.trim();

    const container = document.createElement('div');
    container.className = 'msg-tools-container';

    // copy
    container.appendChild(
      createToolButton('📋', 'Copy', async () => {
        try {
          await navigator.clipboard.writeText(text);
          SA.toast('Copied!');
        } catch (e) {
          SA.say('❌ Copy cheyyadam lo error: ' + SA.esc(e.message));
        }
      })
    );

    // translate
    container.appendChild(
      createToolButton('🌐', 'Translate', async () => {
        try {
          const translated = await SA.ask(
            `Translate the following text to English:\n\n${text}`
          );
          SA.say('🗣️ Translation:\n\n' + SA.md(translated));
        } catch (e) {
          SA.say('❌ Translate lo error: ' + SA.esc(e.message));
        }
      })
    );

    // select / unselect
    container.appendChild(
      createToolButton('🔲', 'Select/Unselect', () => {
        msgEl.classList.toggle('msg-selected');
      })
    );

    // delete
    container.appendChild(
      createToolButton('🗑️', 'Delete', () => {
        msgEl.remove();
        SA.toast('Message deleted');
      })
    );

    msgEl.appendChild(container);
  };

  const processAllMessages = () => {
    getMessageElements().forEach(addToolsToMessage);
  };

  // ---------- MutationObserver ----------
  const observer = new MutationObserver((mutations) => {
    for (const mut of mutations) {
      for (const node of mut.addedNodes) {
        if (!(node instanceof HTMLElement)) continue;
        if (node.matches('.chat-message, .message, .msg')) {
          addToolsToMessage(node);
        } else {
          // maybe a container added, search inside
          node.querySelectorAll('.chat-message, .message, .msg').forEach(addToolsToMessage);
        }
      }
    }
  });

  // ---------- Header Button ----------
  const headerBtn = document.createElement('button');
  headerBtn.dataset.pluginMsgTools = 'toggle';
  headerBtn.title = 'Message Tools';
  headerBtn.style.fontSize = '1.2rem';
  headerBtn.style.background = 'none';
  headerBtn.style.border = 'none';
  headerBtn.style.cursor = 'pointer';
  headerBtn.textContent = '🛠️';
  headerBtn.type = 'button';

  headerBtn.addEventListener('click', () => {
    const enabled = document.body.classList.toggle('msg-tools-enabled');
    if (enabled) {
      processAllMessages();
      SA.toast('Message tools enabled');
    } else {
      SA.toast('Message tools disabled');
    }
  });

  // add to top bar (assume there is a .top-bar or similar)
  const topBar = document.querySelector('.top-bar, header, .header');
  if (topBar) {
    topBar.appendChild(headerBtn);
  } else {
    // fallback: prepend to body
    document.body.insertBefore(headerBtn, document.body.firstChild);
  }

  // start observing the chat container
  const chatContainer = document.querySelector('#chat, .chat, .messages');
  if (chatContainer) {
    observer.observe(chatContainer, { childList: true, subtree: true });
  } else {
    // if not found, observe whole body as fallback
    observer.observe(document.body, { childList: true, subtree: true });
  }

  // initial run (in case messages already present)
  if (document.body.classList.contains('msg-tools-enabled')) {
    processAllMessages();
  }
})();
