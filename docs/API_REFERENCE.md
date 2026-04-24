# GlassBox AI — API Reference

## Authentication

All admin endpoints require a valid JWT token, sent either as:
- **HttpOnly Cookie**: `access_token=Bearer <token>` (set automatically on login)
- **Authorization Header**: `Authorization: Bearer <token>`

Public API endpoints use an API key via the `X-Api-Key` header.

---

## Auth Endpoints

### `POST /auth/login`
Authenticate and receive a JWT token.

**Content-Type**: `application/x-www-form-urlencoded`

| Parameter  | Type   | Required |
|-----------|--------|----------|
| username  | string | ✓ (email) |
| password  | string | ✓        |

**Response** (200):
```json
{
  "status": "success",
  "access_token": "eyJhbG...",
  "token_type": "bearer"
}
```

**Errors**: `401 Invalid credentials`, `429 Too many login attempts`

---

### `POST /auth/logout`
Clear the auth cookie.

### `GET /auth/me`
Get current user profile.

**Response** (200):
```json
{
  "id": "uuid",
  "email": "admin@glassbox.ai",
  "role": "admin",
  "full_name": "Admin User",
  "is_active": true
}
```

### `POST /auth/change-password`
```json
{ "current_password": "old", "new_password": "new123456" }
```

---

## RAG Pipeline

### `POST /admin/rag/query`
Execute the full RAG pipeline and return diagnostic results.

**Request**:
```json
{ "message": "How do I configure the firewall?" }
```

**Response** (200):
```json
{
  "query": "How do I configure the firewall?",
  "retrieved_chunks": [
    { "filename": "manual.pdf", "content": "...", "score": 0.87 }
  ],
  "tool_calls": [
    { "name": "FirewallAPI", "status": "success", "params": {}, "data": "..." }
  ],
  "constructed_prompt": [ { "role": "system", "content": "..." } ],
  "ai_response": "To configure the firewall...",
  "token_count": 1200,
  "cost_usd": 0.0018,
  "from_cache": false,
  "cache_similarity": null,
  "retrieval_ms": 45,
  "tools_ms": 120,
  "context_ms": 5,
  "llm_ms": 800,
  "total_ms": 970
}
```

---

## Documents

### `GET /admin/documents/`
List all documents with embedding status.

### `POST /admin/documents/`
Upload documents (multipart/form-data).

| Parameter | Type | Description |
|-----------|------|-------------|
| files     | File[] | PDF, DOCX, TXT, MD files |

### `DELETE /admin/documents/{document_id}`
Delete a document and all its chunks.

### `POST /admin/documents/{document_id}/process`
Re-process a document (regenerate embeddings).

### `GET /admin/documents/{document_id}/status`
Get embedding job status and progress.

---

## External Tools

### `GET /admin/tools/`
List all active external tools.

### `POST /admin/tools/`
Register a new external REST API tool.

```json
{
  "name": "WeatherAPI",
  "description": "Get current weather data",
  "url": "https://api.weather.com/v1/current",
  "method": "GET",
  "headers": { "Authorization": "Bearer ..." },
  "parameters": { "city": "London" }
}
```

### `PUT /admin/tools/{tool_id}`
Update an existing tool.

### `DELETE /admin/tools/{tool_id}`
Delete a tool.

### `POST /admin/tools/{tool_id}/test`
Test a tool with sample parameters.

```json
{
  "query_params": { "city": "London" },
  "path_params": {},
  "body": {},
  "parameters": {}
}
```

---

## API Keys

### `GET /admin/tools/keys`
List all active API keys.

### `POST /admin/tools/keys?name=MyApp`
Generate a new API key. Returns the raw key **once** — store it securely.

```json
{ "status": "created", "key": "gb-sk-..." }
```

### `DELETE /admin/tools/keys/{key_id}`
Deactivate an API key.

---

## Settings

### `GET /admin/settings/`
List all system settings with types and descriptions.

### `PUT /admin/settings/{key}`
Update a setting.
```json
{ "value": "0.85" }
```

| Setting Key | Type | Range | Description |
|------------|------|-------|-------------|
| min_similarity_score | float | 0.0-1.0 | Min vector similarity for retrieval |
| max_retrieved_chunks | int | 1-50 | Max chunks to retrieve |
| semantic_cache_min_similarity | float | 0.0-1.0 | Min similarity for cache hits |
| llm_provider | string | — | deepseek, huggingface, openai, simulation |
| llm_temperature | float | 0.0-1.0 | LLM creativity |
| llm_max_tokens | int | 100-32000 | Max generated tokens |

### `POST /admin/settings/test-llm`
Test the active LLM provider connection.

---

## Cache

### `GET /admin/cache/`
List all cache entries with stats and memory metrics.

### `DELETE /admin/cache/`
Clear all cache entries.

### `DELETE /admin/cache/key/{key}`
Delete a specific cache entry.

---

## History

### `GET /admin/history/?limit=100`
Fetch recent chat history.

### `GET /admin/history/stats`
Get storage statistics (total messages, bytes used, oldest message).

### `DELETE /admin/history/{conversation_id}`
Delete a conversation pair.

### `DELETE /admin/history/`
Clear all chat history.

---

## Database

### `GET /admin/database/tables`
List all database tables and their columns.

### `GET /admin/database/tables/{table_name}?limit=100&offset=0`
Fetch raw data from a table.

---

## Users

### `GET /admin/users`
List all user accounts.

### `POST /admin/users`
Create a new admin user.
```json
{ "email": "new@admin.com", "password": "secure123", "full_name": "New Admin" }
```

### `POST /admin/change-password`
Admin changes another admin's password.
```json
{ "admin_email": "user@admin.com", "new_password": "newsecure123" }
```

---

## Public API

### `POST /api/v1/chat`
Public chat endpoint, authenticated via API key.

**Headers**: `X-Api-Key: gb-sk-...`

```json
{ "message": "What is the return policy?" }
```

Response matches the admin RAG query response schema.

### `GET /api/v1/health`
Public API health check.

---

## System

### `GET /health`
Backend liveness check.
```json
{ "status": "ok", "service": "glassbox-ai" }
```
