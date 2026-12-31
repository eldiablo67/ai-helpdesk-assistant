(() => {
  const messagesEl = document.getElementById('messages');
  const form = document.getElementById('chat-form');
  const input = document.getElementById('question');
  const sendBtn = document.getElementById('send-btn');
  const suggestionsEl = document.getElementById('suggestions');

  function scrollToBottom() {
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function addMessage(role, text) {
    const row = document.createElement('div');
    row.className = `msg ${role}`;

    const avatar = document.createElement('div');
    avatar.className = 'avatar';
    avatar.textContent = role === 'user' ? 'You' : 'IT';

    const bubble = document.createElement('div');
    bubble.className = 'bubble';
    const p = document.createElement('p');
    p.textContent = text;
    bubble.appendChild(p);

    row.append(avatar, bubble);
    messagesEl.appendChild(row);
    scrollToBottom();
    return { row, bubble };
  }

  function addBotAnswer(data, question) {
    const { row, bubble } = addMessage('bot', data.answer);

    if (!data.sources || data.sources.length === 0) return;

    const meta = document.createElement('div');
    meta.className = 'meta';

    const sources = document.createElement('div');
    sources.className = 'sources';
    data.sources.forEach((src) => {
      const chip = document.createElement('span');
      chip.className = 'source';
      chip.textContent = src.file;
      chip.title = src.title;
      sources.appendChild(chip);
    });
    meta.appendChild(sources);

    if (data.notice) {
      const notice = document.createElement('div');
      notice.className = 'notice';
      notice.textContent = data.notice;
      meta.appendChild(notice);
    }

    const feedback = document.createElement('div');
    feedback.className = 'feedback';
    const label = document.createElement('span');
    label.className = 'thanks';
    label.textContent = 'Was this helpful?';

    const sendFeedback = async (helpful, chosenBtn) => {
      try {
        await fetch('/api/feedback', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ question, helpful }),
        });
      } catch (_) {
        // feedback is optional; ignore network errors
      }
      feedback.querySelectorAll('button').forEach((b) => { b.disabled = true; });
      chosenBtn.classList.add('chosen');
      label.textContent = 'Thanks for the feedback.';
    };

    const up = document.createElement('button');
    up.type = 'button';
    up.textContent = 'Helpful';
    up.addEventListener('click', () => sendFeedback(true, up));

    const down = document.createElement('button');
    down.type = 'button';
    down.textContent = 'Not helpful';
    down.addEventListener('click', () => sendFeedback(false, down));

    feedback.append(label, up, down);
    meta.appendChild(feedback);
    bubble.appendChild(meta);
    scrollToBottom();
  }

  async function ask(question) {
    const q = question.trim();
    if (!q || sendBtn.disabled) return;

    const welcome = document.getElementById('welcome');
    if (welcome) welcome.remove();
    if (suggestionsEl) suggestionsEl.classList.add('visible');

    addMessage('user', q);
    input.value = '';
    sendBtn.disabled = true;

    const thinking = addMessage('bot', 'Searching the help docs...');
    thinking.row.classList.add('thinking');

    try {
      const res = await fetch('/api/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: q }),
      });
      const data = await res.json();
      thinking.row.remove();

      if (!res.ok) {
        addMessage('bot', data.error || 'Something went wrong. Please try again.');
        return;
      }
      addBotAnswer(data, q);
    } catch (err) {
      thinking.row.remove();
      addMessage('bot', 'Could not reach the server. Check that the app is running and try again.');
    } finally {
      sendBtn.disabled = false;
      input.focus();
    }
  }

  form.addEventListener('submit', (event) => {
    event.preventDefault();
    ask(input.value);
  });

  if (suggestionsEl) {
    suggestionsEl.addEventListener('click', (event) => {
      const btn = event.target.closest('.suggestion');
      if (btn) ask(btn.textContent);
    });
  }

  messagesEl.addEventListener('click', (event) => {
    const card = event.target.closest('.suggestion-card');
    if (card) ask(card.querySelector('span').textContent);
  });
})();
