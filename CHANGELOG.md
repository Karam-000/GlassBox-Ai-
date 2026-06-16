# Changelog

All notable changes to GlassBox AI are documented here.

## [2.0] — Long-Term Memory & Hardening

### Added
- **Long-term model memory.** The assistant can keep a small, durable set of notes across
  conversations (stable preferences, standing instructions, lasting facts).
  - Model-driven: a hidden `[[MEMORY: ...]]` directive emitted during a chat is parsed out,
    stored, and stripped from the reply (never shown to the user).
  - Current memories are injected into the system prompt on every request.
  - Size-bounded: `max_memory_entries` and `memory_max_chars`; oldest **unpinned** entries are
    evicted first. De-duplicated on save.
  - New **Memory** admin page (view / add / edit / pin / clear) and
    `GET/POST/PUT/DELETE /admin/memory/` endpoints.
  - New settings: `memory_enabled`, `max_memory_entries`, `memory_max_chars`.
- **Conversation threading.** `ChatRequest` accepts an optional `conversation_id` (echoed in the
  response); chat history is scoped to it instead of being global. The embeddable widget threads
  conversations automatically.
- **One-command launch.** `run.ps1` (Windows) and `run.sh` (macOS/Linux) build and start the full
  stack, auto-generating a `SECRET_KEY`. Database creation, table/admin/settings seeding all happen
  automatically on first boot — no manual setup.
- **Prompt grounding rules.** All personas now require source/tool citation and forbid fabrication.

### Changed
- Prompt empty-states are now descriptive sentences instead of bare `[]`/`null`.
- `chunk_size` setting is now honored (capped at the embedding model's safe ~900-char window).
- Usage logs record real `prompt_tokens` and `completion_tokens` separately.
- Accepted upload types now include `.md` and `.csv`.
- Tightened the LLM tool-router prompt (one tool max, no invented parameters).
- `tools_catalog.json` rewritten to match the live tool-registration schema.
- Token/cookie expiry is configurable via `ACCESS_TOKEN_EXPIRE_MINUTES`.
- Backend now runs multiple uvicorn workers (`UVICORN_WORKERS`, default 2) to use multiple CPU
  cores. (The frontend is served by nginx, not Node, so it needed no change.)

### Fixed
- **Critical:** SSRF protection was a no-op (the rejection was swallowed by a bare `except`).
  Rewritten in `app/core/ssrf.py` to block loopback/private/link-local/reserved + IPv6 (incl. the
  `172.16/12` range and the cloud metadata IP), validated at **both** registration and execution.
- **Access control:** the database explorer and other admin routers now require the admin role
  (`get_current_admin`) instead of any authenticated user.
- In-place mutation of ORM JSON columns (tool `parameters`/`headers`) that leaked across requests.
- Semantic-cache similarity fallback default corrected to `0.70`.
- Failed LLM/provider responses are no longer cached or persisted as real answers.
- Cache savings stats (`saved_cost`, `savings_pct`) are now actually tracked.

### Removed
- Unused dependencies: `langchain-text-splitters`, `requests`, `openai`.

## [1.0] — Initial Release
- Self-hosted RAG admin platform: hybrid retrieval, multi-provider LLM, semantic cache,
  external tool orchestration, document management, API keys, embeddable widget, admin dashboard.
