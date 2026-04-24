# Glassbox AI — Architecture

## Container Architecture

```mermaid
graph TB
    User["Browser :3000"] --> FE["frontend<br/>Vanilla HTML/JS via nginx"]
    User2["API Client"] --> BE

    FE -->|"proxy /api/*"| BE["backend<br/>FastAPI :8000"]

    BE --> DB["db<br/>pgvector/pgvector:pg15<br/>:5432"]
    BE --> RD["redis<br/>redis-stack<br/>:6379"]

    subgraph Docker Compose
        FE
        BE
        DB
        RD
    end
```

## AI & Prompt Orchestration (`prompt_service.py`)

Glassbox AI features a dedicated Prompt Orchestration service that dynamically constructs prompts based on a configured `prompt_mode`:
- **Friendly**: Conversational, polite, and heavily formatted.
- **Strict**: Grounded facts only; explicitly returns "Insufficient data" if unknown.
- **Analysis**: Deeply analytical; compares data points and extracts contradictions.

The active prompt mode, alongside all LLM bounds (temperature, max tokens), can be hot-swapped via the Settings Dashboard.

## Unified PostgreSQL + pgvector

A single `pgvector/pgvector:pg15` container serves as **both** the relational database and the vector store. On first startup the backend runs:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

This enables the `vector` column type used for document chunk embeddings. There is no separate vector database — pgvector handles both traditional SQL queries and similarity search in one place.

**Key tables:**

| Table              | Purpose                              |
|--------------------|--------------------------------------|
| `users`            | Admin/supervisor accounts            |
| `documents`        | Uploaded document metadata           |
| `chunks`           | Document chunks with vector embeddings |
| `external_tools`   | Registered REST API tool definitions |
| `chat_history`     | Conversation history                 |
| `system_settings`  | Runtime configuration                |
| `api_keys`         | Public API keys (hashed)             |
| `usage_logs`       | Token usage and cost tracking        |
| `audit_logs`       | Security audit trail                 |

## Redis (redis-stack)

Redis serves two purposes:

### 1. Semantic Cache
Incoming queries are embedded and compared against cached question vectors using Redis' built-in vector search (`FT.SEARCH` with HNSW indexing). Cache hits skip the LLM call entirely, reducing cost and latency.

### 2. Tool Failure Queue
When an external tool call fails after all retries, the failure context is logged to a Redis key with the pattern:

```
failed_tool_queue:{tool_id}:{timestamp}
```

This allows a background worker or admin to inspect and retry failed calls. The queue payload includes `tool_id`, `tool_name`, `params`, `error`, and `failed_at`.

## External Tool JSON Mapping

External tools are REST APIs registered via the admin dashboard. Each tool has:

- **url** — The endpoint URL (supports path parameters like `{city}`)
- **method** — GET, POST, PUT, etc.
- **headers** — Authentication headers (JSON)
- **parameters** — Default parameters (JSON)
- **sample_json_template** — *(New)* A JSON template for POST/PUT payload mapping

### How `sample_json_template` Works

For POST/PUT requests, if a `sample_json_template` is defined, the connector:

1. Parses the template as JSON
2. Recursively walks the template structure
3. Replaces leaf values with matching keys from the incoming `params`
4. Preserves the exact nested structure the external API expects
5. Merges any extra params that don't match template keys at the top level

**Example:**

Template stored on the tool:
```json
{
  "query": {
    "text": "default",
    "language": "en"
  },
  "options": {
    "limit": 10
  }
}
```

Incoming params: `{"text": "Hello world", "limit": 5, "user_id": "abc"}`

Resulting payload sent to the external API:
```json
{
  "query": {
    "text": "Hello world",
    "language": "en"
  },
  "options": {
    "limit": 5
  },
  "user_id": "abc"
}
```

### Error Handling

The tool connector uses three layers of protection:

1. **Circuit Breaker** — After 3 consecutive failures, the circuit opens for 60 seconds, immediately returning a structured fallback response.
2. **Retry with Backoff** — Up to 2 retries with exponential backoff (1s, 2s).
3. **Structured Fallback** — Errors return `{"error": true, "message": "...", "tool": "...", "fallback": true}` instead of raw strings, preventing downstream crashes.
