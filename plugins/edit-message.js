SA.addCSS(`
  #sa-edit-sheet input {
    width: 100%;
    padding: 12px;
    background: var(--bg);
    color: var(--fg);
    border: 1px solid var(--bd);
    border-radius: 8px;
    font-size: 16px;
    margin-top: 10px;
    outline: none;
  }
  #sa-edit-sheet button {
    width: 100%;
    margin-top: 15px;
    padding: 12px;
    background: var(--acc);
    color: var(--bg);
    border: none;
    border-radius: 8px;
    font-weight: bold;
    font-size: 16px;
  }
  .edited-tag {
    font-size: 10px;
    opacity: 0.6;
    margin-left: 6px;
  }
`);

const styleEl = document.createElement('style');
styleEl.id = 'edit-msg-style';
document.head.appendChild(styleEl);

let editingBubble = null;

document.addEventListener('dblclick', (e) => {
  try {
    const bubble = e.target.closest('.user, [data-sender="user"], .message-user, .chat-bubble.user');
    if (!bubble) return;
    
    // Fallback: check if it looks like a sent message (right aligned or contains user text)
    const textNode = bubble.querySelector('.text, p, span') || bubble;
    const currentText = textNode.innerText.replace('(edited)', '').trim();

    editingBubble = textNode;

    SA.sheet('Edit Message', `
      <div style="color: var(--fg); font-size: 14px; margin-bottom: 5px;">Ikkada message edit chey:</div>
      <input type="text" id="sa-edit-input" value="${SA.esc(currentText)}" />
      <button id="sa-edit-save">Save Change</button>
    `, (panel) => {
      const input = panel.querySelector('#sa-edit-input');
      const btn = panel.querySelector('#sa-edit-save');
      input.focus();
      input.setSelectionRange(input.value.length, input.value.length);

      const save = () => {
        try {
          const val = input.value.trim();
          if (val && editingBubble) {
            editingBubble.innerHTML = SA.esc(val) + '<span class="edited-tag">(edited)</span>';
            SA.toast("Message update ayyindi!");
          }
          // Close sheet if possible by clicking close or backdrop
          const closeBtn = document.querySelector('.sheet-close, .close-sheet, [aria-label="Close"]') || panel.closest('.sheet')?.querySelector('button');
          if(closeBtn) closeBtn.click();
          else panel.parentElement.style.display = 'none';
        } catch(err) {
          SA.toast("Save cheyyadam lo error vachindi");
        }
      };

      btn.onclick = save;
      input.onkeydown = (ev) => {
        if (ev.key === 'Enter') save();
      };
    });
  } catch (err) {
    SA.toast("Edit open avvatledu, malla try chey");
  }
});
