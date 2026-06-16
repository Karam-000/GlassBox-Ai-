# GlassBox AI — AI Pipeline Architecture

## Overview

GlassBox AI implements a Retrieval-Augmented Generation (RAG) pipeline that combines document retrieval, external tool execution, and LLM generation to answer user queries.

```
User Query → Cache Check → Retrieval → Tool Selection → Context Assembly → LLM → Response
```

---

## Architecture Diagram

```mermaid
flowchart TD
    A["User Query"] --> B{"Semantic Cache"}
    B -->|Hit| C["Return Cached Response"]
    B -->|Miss| D["Hybrid Retrieval"]
    D --> D1["Vector Search (pgvector)"]
    D --> D2["Keyword Fallback (ILIKE)"]
    D1 --> E["Merge & Deduplicate"]
    D2 --> E
    E --> F{"Smart Tool Selection"}
    F -->|Tools needed| G["Concurrent Tool Execution"]
    F -->|No tools| H["Context Assembly"]
    G --> H
    H --> I["Prompt Construction"]
    I --> J["LLM Generation"]
    J --> K["Cache Result"]
    K --> L["Return Response"]
```

---

## Pipeline Stages

### 1. Query Encoding
- **Model**: `all-MiniLM-L6-v2` (SentenceTransformer)
- **Dimensions**: 384
- **Output**: Float vector used for both cache lookup and document retrieval

### 2. Semantic Cache (Redis)
- Checks Redis for previously answered similar questions
- Uses cosine similarity with configurable threshold (`semantic_cache_min_similarity`, default: 0.70)
- Falls back to a brute-force cosine scan if Redis `FT.SEARCH` is unavailable
- On hit: returns cached response immediately with `from_cache=true`, records the avoided cost (cache savings stats), and still appends the exchange to the conversation thread
- Failed LLM/provider responses are **never** cached, so a transient outage cannot be served to future similar queries

### 3. Hybrid Retrieval

#### 3a. Vector Search
```sql
SELECT c.content, dv.filename, 1 - (c.embedding <=> :vector) AS similarity
FROM document_chunks c
JOIN document_versions dv ON c.document_version_id = dv.id
ORDER BY c.embedding <=> :vector
LIMIT :top_k
```
- Uses pgvector's `<=>` cosine distance operator
- Filters by `min_similarity_score` (default: 0.30)

#### 3b. Keyword Fallback
- Extracts keywords (stop words removed, sorted by specificity)
- Runs `ILIKE` search as supplementary retrieval
- Assigns a fixed similarity score of 0.60

#### Merging
- Results are deduplicated by first 50 chars of content
- Sorted by similarity score descending
- Limited to `max_retrieved_chunks` (default: 5)

### 4. Smart Tool Selection
- **Strategy**: LLM-assisted tool routing
- The system presents available tools to the LLM as a JSON schema
- The LLM decides which tool to call and extracts parameters from the query
- **Fallback**: `tool:<name>` syntax in the user query

### 5. Tool Execution
- **Engine**: `external_tool_connector.py`
- Features:
  - Circuit breaker (3 failures → open)
  - Exponential backoff retry (3 attempts)
  - Request deduplication
  - Structured error responses
  - Redis failure queue for retry

### 6. Context Assembly
- Combines:
  - System prompt (from `prompt_service.py`) — dynamically adapts based on the active `prompt_mode` (Friendly, Strict, or Analysis) to enforce specific AI personas, plus shared grounding rules that require source/tool citation and forbid fabrication.
  - Retrieved document chunks
  - Tool execution results
  - Recent chat history — last 10 messages **scoped to the request's `conversation_id`** (history no longer bleeds across users/conversations)
  - **Long-term memory (v2)** — current saved notes are injected, and the model is invited to persist a new one via a hidden `[[MEMORY: ...]]` directive that is parsed out and stripped before the reply is returned
  - Tool definitions

### 7. LLM Generation
- **Providers**: DeepSeek, HuggingFace, OpenAI, Ollama (Local), Simulation
- All use OpenAI-compatible chat completion API
- Configurable: temperature, max_tokens
- Concurrency limited to 20 simultaneous requests

### 8. Response & Auditing
- Token count estimated (chars / 4 heuristic), tracked as separate `prompt_tokens` and `completion_tokens`
- Cost calculated at $0.0000015 per token
- Conversation pair stored in `chat_history` under the resolved `conversation_id` (returned in the response so clients can continue the thread)
- Usage logged in `usage_logs`
- Successful results cached in Redis for future queries (failures are skipped)

---

## Embedding Pipeline

### Document Processing Flow
```
Upload → Text Extraction → Chunking → Embedding → PostgreSQL
```

1. **Text Extraction**: pypdf for PDFs, built-in for TXT/MD
2. **Chunking**: `SemanticMarkdownChunker`
   - Preserves markdown structure (headers create boundaries)
   - Flattens markdown tables into natural language
   - Chunk size honors the `chunk_size` setting, hard-capped at ~900 chars to stay within the model's 256-token window (prevents silent embedding truncation)
3. **Embedding**: `all-MiniLM-L6-v2` generates 384-dim vectors
4. **Storage**: pgvector in `document_chunks` table

---

## Configuration Parameters

| Setting | Default | Description |
|---------|---------|-------------|
| `min_similarity_score` | 0.30 | Minimum cosine similarity for retrieval |
| `max_retrieved_chunks` | 5 | Maximum chunks to retrieve |
| `semantic_cache_min_similarity` | 0.70 | Cache hit threshold |
| `llm_temperature` | 0.7 | LLM creativity (0=deterministic, 1=creative) |
| `llm_max_tokens` | 1500 | Max generated tokens |
| `llm_provider` | huggingface | Active LLM provider |
| `memory_enabled` | true | Enable long-term model memory (v2) |
| `max_memory_entries` | 20 | Max stored memories (oldest unpinned evicted first) |
| `memory_max_chars` | 200 | Max characters per memory entry |

---

## Ollama Local Integration (Docker on Windows)

When running GlassBox AI within Docker on Windows and binding to a local Ollama instance, you must adjust specific network configurations to bypass Docker container isolation.

### 1. Endpoint Configuration
From the GlassBox AI UI settings, set the **Ollama URL** to:
`http://host.docker.internal:11434/v1/chat/completions`

> **Why?** Entering `localhost` inside a Docker container tells the backend to look inside itself. `host.docker.internal` acts as a proxy bridge, securely resolving back to your physical Windows host machine where Ollama is actively running.
> **Note**: We exclusively use the `/v1/chat/completions` OpenAI compatibility endpoint rather than Ollama's custom `/api/generate` endpoint. This allows us to reuse our entire complex tool-streaming engine cleanly.

### 2. Windows Environment Variable Configuration
By default, Ollama refuses all connections except those coming strictly from the physical `127.0.0.1`. Traffic originating from the virtual Docker network bridge is explicitly rejected.

**You must unblock Ollama locally:**
1. Quit Ollama completely from the system tray.
2. Open Windows "Edit the system environment variables".
3. Under User Variables, click **New**.
   - **Variable name**: `OLLAMA_HOST`
   - **Variable value**: `0.0.0.0`
4. Save and restart Ollama. The models will now cleanly stream direct to your Docker network!

---

## Optimization Strategies

1. **Semantic Caching**: Avoids redundant LLM calls for similar questions
2. **Hybrid Retrieval**: Vector + keyword ensures recall even with poor embeddings
3. **Concurrent Tool Execution**: `asyncio.gather` runs tools in parallel
4. **Connection Pooling**: SQLAlchemy pool (10 connections, 20 overflow)
5. **Concurrency Limiting**: Semaphore prevents LLM API overload
6. **Circuit Breaking**: Protects against cascading tool failures
7. **Multi-Worker Backend**: uvicorn runs `UVICORN_WORKERS` processes (default 2) to use
   multiple CPU cores. Scale to roughly your core count, but remember each worker loads its
   own copy of the embedding model (RAM grows linearly), and in-memory state (login rate
   limiter, tool circuit breaker, request dedup) is per-worker — back these with Redis if you
   run many workers.

> **Note on the frontend**: the React app is *built* with Node.js but **served by nginx** at
> runtime (it is not a Node server), so it is already concurrent and needs no worker tuning.
> The single-CPU bottleneck to scale is the Python backend, above.
