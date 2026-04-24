# GlassBox AI — Security Documentation

## Authentication

### JWT Token Flow
1. User submits credentials to `POST /auth/login`
2. Server validates against bcrypt-hashed password in PostgreSQL
3. On success, a JWT token is issued with:
   - **Subject (`sub`)**: User's email
   - **Expiry**: 30 minutes from issuance
   - **Algorithm**: HS256
4. Token is returned in the response body AND set as an HttpOnly cookie

### Token Storage
- **Admin UI**: Token stored in `localStorage` or `sessionStorage` (based on "Remember Me")
- **HttpOnly Cookie**: Set alongside localStorage for defense-in-depth
- **API Keys**: Stored as bcrypt hashes — raw key is shown once at creation

### Session Management
- Tokens expire after 30 minutes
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
When registering external tool URLs:
- **Blocked hosts**: `localhost`, `127.0.0.1`, `0.0.0.0`
- **Blocked IP ranges**: `10.x.x.x`, `192.168.x.x`, `169.254.x.x`
- **URL validation**: Must match `https?://` pattern
- **Method validation**: Must be a standard HTTP method

### File Upload Validation
- **Accepted types**: `.pdf`, `.doc`, `.docx`, `.txt`, `.md`, `.csv`
- **Size limit**: Configurable via `MAX_UPLOAD_SIZE_MB` (default: 50MB)

### Password Policy
- **Minimum length**: 8 characters
- **Hashing**: PBKDF2-SHA256 via passlib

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
