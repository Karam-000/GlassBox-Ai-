# GlassBox AI — Chatbot Widget Integration Guide

## Quick Start

Add this single line to any webpage to embed the GlassBox AI chatbot:

```html
<script
  src="https://your-domain.com/chatbot-widget.js"
  data-api-url="https://your-glassbox-api.com"
  data-api-key="gb-sk-your-api-key-here"
  data-title="Support Bot">
</script>
```

That's it! A chat bubble will appear in the bottom-right corner.

---

## Step-by-Step Setup

### 1. Generate an API Key

1. Log in to the GlassBox Admin dashboard
2. Navigate to **Tools & API Keys**
3. Click **Generate API Key** and enter a name (e.g., "Website Widget")
4. **Copy the key immediately** — it won't be shown again
5. The key format is: `gb-sk-...`

### 2. Add the Widget Script

Place the script tag before `</body>` on your page:

```html
<script
  src="https://your-domain.com/chatbot-widget.js"
  data-api-url="https://your-api.com"
  data-api-key="gb-sk-abc123..."
  data-title="Help Center"
  data-subtitle="Ask me anything"
  data-accent="#6366f1"
  data-position="right">
</script>
```

### 3. Upload Knowledge Documents

1. Go to **Documents** in the admin panel
2. Upload PDFs, DOCX, TXT, or MD files
3. Wait for embedding processing to complete
4. The chatbot will now answer questions using your documents

---

## Configuration Options

| Attribute | Default | Description |
|-----------|---------|-------------|
| `data-api-url` | `http://127.0.0.1:8000` | GlassBox API server URL |
| `data-api-key` | — | **Required**. API key from admin panel |
| `data-title` | `GlassBox AI` | Chat window title |
| `data-subtitle` | `Ask me anything` | Subtitle below title |
| `data-accent` | `#3b82f6` | Primary color (hex) |
| `data-position` | `right` | `right` or `left` |
| `data-placeholder` | `Type your message...` | Input placeholder text |

---

## Framework Examples

### React
```jsx
import { useEffect } from 'react';

function ChatWidget() {
  useEffect(() => {
    const script = document.createElement('script');
    script.src = '/chatbot-widget.js';
    script.setAttribute('data-api-url', 'https://api.example.com');
    script.setAttribute('data-api-key', 'gb-sk-...');
    script.setAttribute('data-title', 'Help');
    document.body.appendChild(script);
    return () => document.body.removeChild(script);
  }, []);

  return null;
}
```

### Next.js
```jsx
import Script from 'next/script';

export default function Layout({ children }) {
  return (
    <>
      {children}
      <Script
        src="/chatbot-widget.js"
        strategy="afterInteractive"
        data-api-url="https://api.example.com"
        data-api-key="gb-sk-..."
      />
    </>
  );
}
```

### WordPress
Add to your theme's `footer.php` before `</body>`:
```php
<script
  src="<?php echo get_template_directory_uri(); ?>/js/chatbot-widget.js"
  data-api-url="https://your-api.com"
  data-api-key="gb-sk-...">
</script>
```

---

## Customization

### Custom Colors
```html
<!-- Purple theme -->
<script src="chatbot-widget.js" data-accent="#8b5cf6" ...></script>

<!-- Green theme -->
<script src="chatbot-widget.js" data-accent="#10b981" ...></script>

<!-- Dark theme -->
<script src="chatbot-widget.js" data-accent="#1e293b" ...></script>
```

### Left-aligned
```html
<script src="chatbot-widget.js" data-position="left" ...></script>
```

---

## Security Notes

1. **API Key Scope**: API keys only have access to the `/api/v1/chat` endpoint
2. **CORS**: Ensure your GlassBox API server allows requests from your website's domain
3. **Rate Limiting**: Consider implementing rate limiting per API key for production
4. **Key Rotation**: Generate new keys periodically and deactivate old ones
5. **HTTPS**: Always use HTTPS in production for both the widget source and API URL

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Widget doesn't appear | Check browser console for JS errors. Verify script src path. |
| "No API key configured" | Add `data-api-key` attribute to script tag |
| "Error 403" | API key is invalid or deactivated. Generate a new one. |
| "Error 500" | Check GlassBox backend logs. Verify database/Redis connections. |
| CORS errors | Add your domain to the backend CORS configuration |
| Widget overlaps content | Adjust `data-position` or add CSS overrides |
