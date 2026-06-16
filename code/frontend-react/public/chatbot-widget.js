/**
 * GlassBox AI — Embeddable Chatbot Widget
 * Lightweight, self-contained chat bubble for any website.
 *
 * Usage:
 *   <script
 *     src="https://your-domain.com/chatbot-widget.js"
 *     data-api-url="https://your-api.com"
 *     data-api-key="gb-sk-..."
 *     data-title="Support"
 *     data-accent="#3b82f6"
 *     data-position="right">
 *   </script>
 */
(function () {
  'use strict';

  // ── Configuration ────────────────────────
  const script = document.currentScript;
  const CONFIG = {
    apiUrl: script?.getAttribute('data-api-url') || 'http://127.0.0.1:8000',
    apiKey: script?.getAttribute('data-api-key') || '',
    title: script?.getAttribute('data-title') || 'GlassBox AI',
    subtitle: script?.getAttribute('data-subtitle') || 'Ask me anything',
    accent: script?.getAttribute('data-accent') || '#3b82f6',
    position: script?.getAttribute('data-position') || 'right',
    placeholder: script?.getAttribute('data-placeholder') || 'Type your message...',
  };

  // ── State ────────────────────────────────
  let isOpen = false;
  let messages = [];
  let isLoading = false;
  let conversationId = null; // set from the first response, sent on follow-ups

  // ── Styles ───────────────────────────────
  const css = `
    #gb-widget-container * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Inter', system-ui, -apple-system, sans-serif; }

    #gb-fab {
      position: fixed; bottom: 24px; ${CONFIG.position}: 24px;
      width: 56px; height: 56px; border-radius: 50%;
      background: ${CONFIG.accent}; color: #fff;
      border: none; cursor: pointer; z-index: 99999;
      display: flex; align-items: center; justify-content: center;
      font-size: 22px;
      box-shadow: 0 4px 20px ${CONFIG.accent}44;
      transition: transform 0.2s, box-shadow 0.2s;
    }
    #gb-fab:hover { transform: scale(1.08); box-shadow: 0 6px 28px ${CONFIG.accent}66; }

    #gb-chat {
      position: fixed; bottom: 92px; ${CONFIG.position}: 24px;
      width: 380px; max-height: 520px; height: 520px;
      border-radius: 16px; overflow: hidden;
      background: #fff; z-index: 99998;
      box-shadow: 0 12px 48px rgba(0,0,0,0.15);
      display: none; flex-direction: column;
      animation: gbSlideUp 0.25s ease;
    }
    #gb-chat.open { display: flex; }

    @keyframes gbSlideUp { from { opacity: 0; transform: translateY(16px); } to { opacity: 1; transform: translateY(0); } }

    #gb-header {
      background: ${CONFIG.accent}; color: #fff;
      padding: 16px 18px; display: flex; align-items: center; gap: 12px;
    }
    #gb-header-icon {
      width: 36px; height: 36px; border-radius: 10px;
      background: rgba(255,255,255,0.2); display: flex;
      align-items: center; justify-content: center; font-size: 16px;
    }
    #gb-header-text h3 { font-size: 15px; font-weight: 700; }
    #gb-header-text p { font-size: 11px; opacity: 0.8; }

    #gb-messages {
      flex: 1; overflow-y: auto; padding: 16px;
      display: flex; flex-direction: column; gap: 10px;
      background: #f9fafb;
    }
    #gb-messages::-webkit-scrollbar { width: 4px; }
    #gb-messages::-webkit-scrollbar-thumb { background: #d1d5db; border-radius: 4px; }

    .gb-msg {
      max-width: 85%; padding: 10px 14px;
      border-radius: 14px; font-size: 13.5px; line-height: 1.5;
      word-wrap: break-word;
    }
    .gb-msg-user {
      align-self: flex-end;
      background: ${CONFIG.accent}; color: #fff;
      border-bottom-right-radius: 4px;
    }
    .gb-msg-ai {
      align-self: flex-start;
      background: #fff; color: #1f2937;
      border: 1px solid #e5e7eb;
      border-bottom-left-radius: 4px;
    }
    .gb-msg-ai strong { color: #111827; }

    .gb-typing {
      display: flex; gap: 4px; padding: 12px 16px; align-self: flex-start;
    }
    .gb-typing-dot {
      width: 7px; height: 7px; border-radius: 50%;
      background: #9ca3af; animation: gbBounce 1.2s infinite;
    }
    .gb-typing-dot:nth-child(2) { animation-delay: 0.2s; }
    .gb-typing-dot:nth-child(3) { animation-delay: 0.4s; }
    @keyframes gbBounce { 0%, 60%, 100% { transform: translateY(0); } 30% { transform: translateY(-6px); } }

    #gb-input-area {
      display: flex; padding: 12px; gap: 8px;
      border-top: 1px solid #e5e7eb; background: #fff;
    }
    #gb-input {
      flex: 1; border: 1px solid #e5e7eb; border-radius: 10px;
      padding: 10px 14px; font-size: 13.5px; outline: none;
      transition: border-color 0.15s;
    }
    #gb-input:focus { border-color: ${CONFIG.accent}; }
    #gb-send {
      width: 40px; height: 40px; border-radius: 10px;
      background: ${CONFIG.accent}; color: #fff;
      border: none; cursor: pointer; font-size: 14px;
      transition: background 0.15s;
    }
    #gb-send:hover { filter: brightness(1.1); }
    #gb-send:disabled { opacity: 0.5; cursor: not-allowed; }

    @media (max-width: 480px) {
      #gb-chat { width: calc(100vw - 32px); ${CONFIG.position}: 16px; bottom: 80px; max-height: 70vh; }
    }
  `;

  // ── Build DOM ────────────────────────────
  function init() {
    // Inject styles
    const styleEl = document.createElement('style');
    styleEl.textContent = css;
    document.head.appendChild(styleEl);

    // Container
    const container = document.createElement('div');
    container.id = 'gb-widget-container';

    // FAB
    const fab = document.createElement('button');
    fab.id = 'gb-fab';
    fab.innerHTML = '💬';
    fab.addEventListener('click', toggleChat);

    // Chat window
    const chat = document.createElement('div');
    chat.id = 'gb-chat';
    chat.innerHTML = `
      <div id="gb-header">
        <div id="gb-header-icon">🤖</div>
        <div id="gb-header-text">
          <h3>${CONFIG.title}</h3>
          <p>${CONFIG.subtitle}</p>
        </div>
      </div>
      <div id="gb-messages"></div>
      <div id="gb-input-area">
        <input id="gb-input" type="text" placeholder="${CONFIG.placeholder}">
        <button id="gb-send">➤</button>
      </div>`;

    container.appendChild(chat);
    container.appendChild(fab);
    document.body.appendChild(container);

    // Events
    document.getElementById('gb-send').addEventListener('click', sendMessage);
    document.getElementById('gb-input').addEventListener('keypress', e => {
      if (e.key === 'Enter') sendMessage();
    });

    // Welcome message
    addMessage('ai', `Hi! I'm ${CONFIG.title}. How can I help you today?`);
  }

  // ── Toggle ───────────────────────────────
  function toggleChat() {
    isOpen = !isOpen;
    const chat = document.getElementById('gb-chat');
    if (isOpen) {
      chat.classList.add('open');
      document.getElementById('gb-input').focus();
    } else {
      chat.classList.remove('open');
    }
  }

  // ── Add Message ──────────────────────────
  function addMessage(role, content) {
    messages.push({ role, content });
    const container = document.getElementById('gb-messages');
    const el = document.createElement('div');
    el.className = `gb-msg gb-msg-${role === 'user' ? 'user' : 'ai'}`;
    el.innerHTML = content
      .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
      .replace(/\n/g, '<br>');
    container.appendChild(el);
    container.scrollTop = container.scrollHeight;
  }

  // ── Typing Indicator ─────────────────────
  function showTyping() {
    const container = document.getElementById('gb-messages');
    const typing = document.createElement('div');
    typing.className = 'gb-typing';
    typing.id = 'gb-typing';
    typing.innerHTML = '<div class="gb-typing-dot"></div><div class="gb-typing-dot"></div><div class="gb-typing-dot"></div>';
    container.appendChild(typing);
    container.scrollTop = container.scrollHeight;
  }

  function hideTyping() {
    const el = document.getElementById('gb-typing');
    if (el) el.remove();
  }

  // ── Send Message ─────────────────────────
  async function sendMessage() {
    if (isLoading) return;
    const input = document.getElementById('gb-input');
    const text = input.value.trim();
    if (!text) return;

    input.value = '';
    addMessage('user', text);

    if (!CONFIG.apiKey) {
      addMessage('ai', '⚠️ No API key configured. Please add `data-api-key` to the widget script tag.');
      return;
    }

    isLoading = true;
    document.getElementById('gb-send').disabled = true;
    showTyping();

    try {
      const response = await fetch(`${CONFIG.apiUrl}/api/v1/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Api-Key': CONFIG.apiKey,
        },
        body: JSON.stringify({ message: text, conversation_id: conversationId }),
      });

      hideTyping();

      if (!response.ok) {
        const errData = await response.json().catch(() => ({}));
        throw new Error(errData.detail || `Error ${response.status}`);
      }

      const data = await response.json();
      if (data.conversation_id) conversationId = data.conversation_id;
      addMessage('ai', data.ai_response || 'I couldn\'t generate a response.');
    } catch (err) {
      hideTyping();
      addMessage('ai', `Sorry, something went wrong: ${err.message}`);
    } finally {
      isLoading = false;
      document.getElementById('gb-send').disabled = false;
    }
  }

  // ── Initialize on DOM Ready ──────────────
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
