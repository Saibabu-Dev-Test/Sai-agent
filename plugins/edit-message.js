// edit-message plugin – adds a simple /edit command to modify sent messages
(function() {
  // add a hidden marker for verification
  const marker = document.createElement('div');
  marker.id = 'plugin-edit-message-marker';
  marker.style.display = 'none';
  document.body.appendChild(marker);

  // helper: find a message element by possible attributes
  function findMessageEl(id) {
    // try common selectors – adjust if your app uses different ones
    return (
      document.querySelector(`[data-msg-id="${id}"]`) ||
      document.querySelector(`[data-id="${id}"]`) ||
      document.querySelector(`.message[data-id="${id}"]`) ||
      document.querySelector(`.msg[data-id="${id}"]`)
    );
  }

  // register the /edit command
  SA.addCommand('edit', 'Edit a sent message by its id', async (argText) => {
    try {
      if (!argText) {
        SA.say('⚠️ Usage: `/edit <msgId> <newText>`');
        return;
      }
      const parts = argText.trim().split(/\s+/);
      const msgId = parts.shift();
      const newText = parts.join(' ');
      if (!msgId || !newText) {
        SA.say('⚠️ Both message id and new text are required.');
        return;
      }

      const msgEl = findMessageEl(msgId);
      if (!msgEl) {
        SA.say(`❌ Message with id "${msgId}" not found.`);
        return;
      }

      // assume the text is inside an element with class "content" or similar
      const contentEl = msgEl.querySelector('.content') || msgEl;
      contentEl.textContent = newText;

      SA.say(`✅ Message ${msgId} edited.`);
    } catch (e) {
      console.error(e);
      SA.say('❗️ Edit failed: ' + SA.esc(e.message));
    }
  });
})();
