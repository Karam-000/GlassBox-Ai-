# GlassBox AI - Embedded Chatbot Widget

This document provides the integration module for customers wanting to embed GlassBox AI into their own software using their generated API Key.

## Integration Steps

1. Generate a public API Key from your GlassBox AI Admin Dashboard (`/admin/tools/keys`).
2. Include the HTML and JavaScript snippet below in your application, right before the closing `</body>` tag.
3. Replace `YOUR_GLASSBOX_API_KEY` with your generated key.
4. Replace `YOUR_GLASSBOX_BACKEND_URL` with your hosted backend URL (e.g., `https://api.yourdomain.com`).

## The Code

```html
<!-- GlassBox AI Widget Container -->
<div id="glassbox-widget-container"></div>

<style>
  #glassbox-widget {
    position: fixed;
    bottom: 20px;
    right: 20px;
    width: 350px;
    height: 500px;
    background: white;
    border-radius: 12px;
    box-shadow: 0 10px 40px rgba(0,0,0,0.15);
    display: flex;
    flex-direction: column;
    font-family: system-ui, -apple-system, sans-serif;
    overflow: hidden;
    border: 1px solid #e5e7eb;
    z-index: 99999;
  }
  #gb-header {
    background: #0f172a;
    color: white;
    padding: 16px;
    font-weight: 600;
  }
  #gb-messages {
    flex-grow: 1;
    padding: 16px;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 12px;
    background: #f8fafc;
  }
  .gb-msg { padding: 10px 14px; border-radius: 8px; max-width: 85%; font-size: 14px; line-height: 1.4; }
  .gb-user { background: #3b82f6; color: white; align-self: flex-end; }
  .gb-ai { background: #e2e8f0; color: #1e293b; align-self: flex-start; }
  #gb-input-area {
    display: flex;
    padding: 12px;
    border-top: 1px solid #e5e7eb;
    background: white;
  }
  #gb-input { flex-grow: 1; padding: 10px; border: 1px solid #cbd5e1; border-radius: 6px; outline: none; }
  #gb-send { background: #0f172a; color: white; border: none; padding: 0 16px; margin-left: 8px; border-radius: 6px; cursor: pointer; }
  #gb-send:disabled { background: #94a3b8; cursor: not-allowed; }
</style>

<script>
  const CONFIG = {
    API_KEY: "YOUR_GLASSBOX_API_KEY",
    API_URL: "YOUR_GLASSBOX_BACKEND_URL/api/v1/chat"
  };

  // Initialize DOM
  document.getElementById('glassbox-widget-container').innerHTML = `
    <div id="glassbox-widget">
      <div id="gb-header">🤖 GlassBox AI</div>
      <div id="gb-messages">
        <div class="gb-msg gb-ai">Hello! How can I assist you today?</div>
      </div>
      <div id="gb-input-area">
        <input type="text" id="gb-input" placeholder="Type a message..." autocomplete="off" />
        <button id="gb-send">Send</button>
      </div>
    </div>
  `;

  const messagesDiv = document.getElementById('gb-messages');
  const input = document.getElementById('gb-input');
  const sendBtn = document.getElementById('gb-send');

  async function sendMessage() {
    const text = input.value.trim();
    if (!text) return;

    // Add User Message
    messagesDiv.innerHTML += `<div class="gb-msg gb-user">${text}</div>`;
    input.value = '';
    sendBtn.disabled = true;
    messagesDiv.scrollTop = messagesDiv.scrollHeight;

    try {
      const response = await fetch(CONFIG.API_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-API-Key': CONFIG.API_KEY },
        body: JSON.stringify({ message: text })
      });
      const data = await response.json();
      const reply = data.reply || data.response || "Sorry, I couldn't process that.";
      messagesDiv.innerHTML += `<div class="gb-msg gb-ai">${reply}</div>`;
    } catch (err) {
      messagesDiv.innerHTML += `<div class="gb-msg gb-ai" style="color:red;">Error connecting to service.</div>`;
    } finally {
      sendBtn.disabled = false;
      messagesDiv.scrollTop = messagesDiv.scrollHeight;
    }
  }

  sendBtn.addEventListener('click', sendMessage);
  input.addEventListener('keypress', (e) => e.key === 'Enter' && sendMessage());
</script>
```