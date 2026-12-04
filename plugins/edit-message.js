// edit-message plugin for Sai Agent
(function() {
  // Ensure SA API is available
  if (typeof SA !== 'object' || typeof SA.addCommand !== 'function') {
    console.error('edit-message plugin: SA API not available');
    return;
  }

  // Add minimal CSS for the edit button
  SA.addCSS(`
    .edit-msg-btn {
      cursor: pointer;
      opacity: 0.6;
      margin-left: 6px;
      font-size: 0.9em;
      user-select: none;
    }
    .edit-msg-btn:hover {
      opacity: 1;
    }
    .edit-msg-btn::before {
      content: "✏️";
    }
    /* Mark this style for verification */
    style[data-plugin="edit-message"] {}
  `);

  // Helper to safely escape HTML (prevent XSS)
  function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
  }

  // Add edit button to a single message element
  function addEditButton(msgEl) {
    if (!msgEl || msgEl.querySelector('.edit-msg-btn')) return; // already added

    // Find the element that holds the message text
    // Try common selectors; fallback to the whole msgEl
    let textEl = msgEl.querySelector('.message-text') ||
                 msgEl.querySelector('.text') ||
                 msgEl.querySelector('p') ||
                 msgEl;

    // Create button
    const btn = document.createElement('span');
    btn.className = 'edit-msg-btn';
    btn.title = 'Edit message';
    btn.addEventListener('click', async (e) => {
      e.stopPropagation();
      try {
        const current = textEl.innerText || '';
        const newText = prompt('Edit your message:', current);
        if (newText === null) return; // cancelled
        // Update DOM
        textEl.innerHTML = escapeHtml(newText);
        SA.say('✅ Message updated');
      } catch (err) {
        SA.say('❌ Error editing message: ' + SA.esc(err.message));
      }
    });

    // Append button after the text element
    textEl.appendChild(btn);
  }

  // Process existing messages on load
  function initExisting() {
    // Try a few possible selectors for sent messages
    const selectors = [
      '.message.sent',
      '.sent-message',
      '.chat-message.sent',
      '.chat-message[data-sent="true"]',
      '.message[data-direction="outgoing"]'
    ];
    let msgs = [];
    selectors.forEach(sel => {
      msgs = msgs.concat(Array.from(document.querySelectorAll(sel)));
    });
    msgs.forEach(addEditButton);
  }

  // Observe future messages being added
  function observeNewMessages() {
    // Find the container that holds messages
    const containerSelectors = [
      '#chatContainer',
      '.chat-messages',
      '.messages',
      '#messages',
      '.conversation'
    ];
    let container = null;
    for (const sel of containerSelectors) {
      container = document.querySelector(sel);
      if (container) break;
    }
    if (!container) return; // cannot observe without container

    const observer = new MutationObserver((mutList) => {
      for (const mut of mutList) {
        if (mut.type === 'childList' && mut.addedNodes.length) {
          mut.addedNodes.forEach(node => {
            if (!(node instanceof HTMLElement)) return;
            // If the added node is a message element
            if (node.matches && (node.matches('.message.sent') ||
                                 node.matches('.sent-message') ||
                                 node.matches('.chat-message.sent') ||
                                 node.matches('.chat-message[data-sent="true"]') ||
                                 node.matches('.message[data-direction="outgoing"]'))) {
              addEditButton(node);
            } else {
              // Maybe the message is nested inside
              const innerMsg = node.querySelector('.message.sent, .sent-message, .chat-message.sent, .chat-message[data-sent="true"], .message[data-direction="outgoing"]');
              if (innerMsg) addEditButton(innerMsg);
            }
          });
        }
      }
    });

    observer.observe(container, { childList: true, subtree: true });
  }

  // Hook into SA's send event to add button to the just-sent message
  SA.onSend((text) => {
    // Delay a tick to let the UI render the new message
    setTimeout(() => {
      initExisting(); // re-scan for any new sent messages
    }, 100);
  });

  // Initial run
  initExisting();
  observeNewMessages();
})();
