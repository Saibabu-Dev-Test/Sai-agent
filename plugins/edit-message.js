// edit-message plugin for Sai Agent
// Allows user to edit their own sent messages locally.

(() => {
  const PLUGIN_ID = 'edit-message';
  let editMode = false; // whether edit mode is active

  // Add a header button to toggle edit mode
  SA.addHeaderButton('✏️', 'Edit Message', () => {
    editMode = !editMode;
    const btn = document.querySelector(`button[data-plugin="${PLUGIN_ID}"]`);
    if (btn) {
      btn.style.opacity = editMode ? '0.6' : '1';
    }
    SA.toast(editMode ? 'Edit mode ON' : 'Edit mode OFF');
  });

  // Mark the button with a data attribute for verification
  SA.onSend(() => {
    // after the UI is ready, tag the button
    const btn = document.querySelector('.top-bar button:last-child');
    if (btn) btn.dataset.plugin = PLUGIN_ID;
  });

  // Basic CSS for edit mode cursor
  SA.addCSS(`
    button[data-plugin="${PLUGIN_ID}"] { transition: opacity .2s; }
    .${PLUGIN_ID}-editable { cursor: pointer; outline: 2px dashed var(--acc); }
  `);

  // Helper: find the nearest message element that belongs to the user
  function findMessageEl(target) {
    // try common selectors; adjust if app changes
    return target.closest('[data-message-id], .msg, .message, .bubble');
  }

  // Click handler for editing messages
  document.addEventListener('click', async (e) => {
    if (!editMode) return;

    const msgEl = findMessageEl(e.target);
    if (!msgEl) return;

    // Optional: only allow editing of own messages
    // Assuming own messages have a class like 'sent' or attribute data-sent-by-me
    const isOwn = msgEl.classList.contains('sent') || msgEl.dataset.sentBy === 'me';
    if (!isOwn) {
      SA.toast('Only your own messages can be edited');
      return;
    }

    // Extract current text – try common child selectors
    const textNode = msgEl.querySelector('.text') || msgEl.querySelector('.content') || msgEl;
    const currentText = textNode ? textNode.innerText : '';

    // Open a bottom sheet with a textarea
    SA.sheet('Edit Message',
      `<textarea id="editTxt" style="width:100%;height:150px;">${SA.esc(currentText)}</textarea>
       <button id="saveEdit" style="margin-top:8px;padding:6px 12px;background:${'var(--acc)'};color:${'var(--fg)'};border:none;border-radius:4px;">Save</button>`,
      (panel) => {
        const saveBtn = panel.querySelector('#saveEdit');
        const txtArea = panel.querySelector('#editTxt');
        saveBtn.onclick = () => {
          const newText = txtArea.value.trim();
          if (newText) {
            // Update UI
            if (textNode) textNode.innerText = newText;
            SA.toast('Message edited');
          } else {
            SA.toast('Empty message not saved');
          }
          panel.remove();
        };
      }
    );
  });

  // Optional: highlight messages when edit mode is on
  const observer = new MutationObserver(() => {
    if (!editMode) {
      document.querySelectorAll(`.${PLUGIN_ID}-editable`).forEach(el => el.classList.remove(PLUGIN_ID + '-editable'));
      return;
    }
    document.querySelectorAll('[data-message-id], .msg, .message, .bubble').forEach(el => {
      const isOwn = el.classList.contains('sent') || el.dataset.sentBy === 'me';
      if (isOwn) el.classList.add(PLUGIN_ID + '-editable');
    });
  });
  observer.observe(document.body, { childList: true, subtree: true });
})();
