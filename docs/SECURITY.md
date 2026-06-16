# GlassBox AI — Security Documentation

## Authentication

### JWT Token Flow
1. User submits credentials to `POST /auth/login`
2. Server validates against the PBKDF2-SHA256-hashed password in PostgreSQL
3. On success, a JWT token is issued with:
   - **Subject (`sub`)**: User's email
   - **Expiry**: `ACCESS_TOKEN_EXPIRE_MINUTES` from issuance (default 30 minutes)
   - **Algorithm**: HS256
4. Token is returned in the response body AND set as an HttpOnly cookie

### Token Storage
- **Admin UI**: Token stored in `localStorage` or `sessionStorage` (based on "Remember Me")
- **HttpOnly Cookie**: Set alongside localStorage for defense-in-depth
- **API Keys**: Stored as bcrypt hashes — raw key is shown once at creation

### Session Management
- Tokens expire after `ACCESS_TOKEN_EXPIRE_MINUTES` (default 30 minutes); the cookie `max_age` is derived from the same value
- On 401 response, frontend auto-redirects to login
- Logout clears both cookie and localStorage

---

## API Key Authentication

For public API access (chatbot integrations):

1. Admin generates a key via `POST /admin/tools/keys?name=MyWidget`
2. Server generates `gb-sk-{random}` and stores bcrypt hash + 10-char prefix
3. Raw key is returned **once** — must be copied immediately
4. Client sends key in `X-Api-Key` header for each request
5. Server matches prefix → verifies bcrypt hash
6. `last_used_at` is updated on each successful authentication

---

## Authorization

| Endpoint Pattern | Required Role | Auth Method |
|-----------------|---------------|-------------|
| `/admin/*` | admin | JWT (cookie/header) |
| `/api/v1/*` | — | API Key |
| `/auth/login` | — | None (public) |
| `/health` | — | None (public) |

---

## Rate Limiting

### Login Rate Limiting
- **Window**: 60 seconds
- **Max Attempts**: 10 per IP address
- **Response**: HTTP 429 with "Too many login attempts"
- **Storage**: In-memory (resets on restart)

### Recommendation for Production
Replace in-memory rate limiting with Redis-based counters for multi-worker deployments.

---

## Input Validation

### SSRF Protection (External Tools)
URLs are validated (`app/core/ssrf.py`) both **when a tool is registered** and
**again at execution time** (defends against DNS rebinding and hosts that
become internal after registration). A URL is rejected if it resolves to any:
- **Loopback** (`127.0.0.0/8`, `::1`, `localhost`)
- **Private** range (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, plus IPv6 ULA)
- **Link-local** (`169.254.0.0/16` incl. the cloud metadata IP, IPv6 `fe80::/10`)
- **Reserved / multicast / unspecified** address
- non-`http(s)` scheme

DNS is resolved and **every** returned address is checked, so a hostname that
maps to an internal IP is blocked even though the literal string looks public.

### File Upload Validation
- **Accepted types**: `.pdf`, `.doc`, `.docx`, `.txt`, `.md`, `.csv`
- **Size limit**: Configurable via `MAX_UPLOAD_SIZE_MB` (default: 50MB)

### Password Policy
- **Minimum length**: 8 characters
- **Hashing**: PBKDF2-SHA256 via passlib

> **Note**: API keys (`gb-sk-*`) are hashed with **bcrypt**; user passwords use **PBKDF2-SHA256**.

---

## Data Protection

### Sensitive Data Handling
- Passwords are never returned in API responses
- API keys are never stored in plain text (bcrypt hash only)
- LLM provider tokens are stored in the database but never returned to the frontend
- JWT secret key is loaded from environment variables

### Database Security
- Connection pool with settings: `pool_size=10`, `max_overflow=20`, `pool_recycle=1800`
- `pool_pre_ping=True` for connection liveness checks
- pgvector extension for vector data isolation

---

## Audit Trail

All administrative actions are logged to the `audit_logs` table:

| Column | Description |
|--------|-------------|
| `user_id` | UUID of the admin who performed the action |
| `action` | Action type (e.g., `CREATE_TOOL`, `GENERATE_API_KEY`) |
| `entity_type` | Affected entity type (e.g., `ExternalTool`, `ApiKey`) |
| `entity_id` | UUID of the affected entity |
| `metadata` | JSON with additional details |
| `created_at` | Timestamp (UTC) |

### Audited Actions
- `CREATE_ADMIN` — New admin user created
- `CREATE_TOOL` — External tool registered
- `UPDATE_TOOL` — Tool configuration changed
- `UPDATE_SETTING` — System setting modified
- `GENERATE_API_KEY` — API key generated
- `DELETE_API_KEY` — API key deactivated
- `ADMIN_SET_ADMIN_PASSWORD` — Password change by admin

---

## CORS Configuration

```python
allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?"
allow_credentials=True
allow_methods=["*"]
allow_headers=["*"]
```

**Production Recommendation**: Replace regex with explicit origin whitelist.

---

## Deployment Security Checklist

- [ ] Set strong `SECRET_KEY` (≥32 random chars)
- [ ] Set `secure=True` on cookies for HTTPS
- [ ] Restrict CORS to production domains
- [ ] Enable Redis authentication (`requirepass`)
- [ ] Use PostgreSQL SSL connections
- [ ] Set `MAX_UPLOAD_SIZE_MB` appropriately
- [ ] Run behind a reverse proxy (nginx/Caddy)
- [ ] Enable access logging
- [ ] Rotate API keys periodically
- [ ] Monitor audit logs
