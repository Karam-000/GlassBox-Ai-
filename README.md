<div align="center">
  <img src="logo.png" alt="GlassBox AI" width="120" />
  <h1>GlassBox AI</h1>
  <p><strong>Self-hosted AI admin platform with RAG pipelines, multi-provider LLM support, external tool orchestration, and semantic caching.</strong></p>

  <p>
    <a href="#features"><img src="https://img.shields.io/badge/Features-12+-blue?style=flat-square" alt="Features" /></a>
    <a href="#quick-start"><img src="https://img.shields.io/badge/Docker-Ready-2496ED?style=flat-square&logo=docker&logoColor=white" alt="Docker" /></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-green?style=flat-square" alt="License" /></a>
    <img src="https://img.shields.io/badge/Python-3.13-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python" />
    <img src="https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=black" alt="React" />
  </p>
</div>

---

## 🔍 What is GlassBox AI?

GlassBox AI is a **fully self-hosted, open-source AI administration platform** that gives you complete visibility and control over your RAG (Retrieval-Augmented Generation) pipeline. Upload documents, connect external APIs, configure LLM providers, and watch every step of the AI reasoning process in real time — all from a premium admin dashboard.

Unlike black-box AI solutions, GlassBox makes every pipeline stage transparent: query encoding, semantic cache lookup, vector retrieval, tool selection, context assembly, and LLM generation.

---

## ✨ Features

| Category | Features |
|----------|----------|
| **RAG Pipeline** | Hybrid vector + keyword retrieval, semantic markdown chunking, animated pipeline visualization |
| **Multi-Provider LLM** | OpenAI, DeepSeek, HuggingFace, Ollama (local), and Simulation mode |
| **Prompt Engine** | 3 configurable personas — Friendly, Strict, Analysis |
| **Semantic Cache** | Redis-backed cosine similarity cache with configurable thresholds |
| **External Tools** | Register REST APIs with dynamic JSON template mapping, SSRF protection |
| **Tool Resilience** | Circuit breaker, exponential backoff, request deduplication, Redis failure queue |
| **Document Management** | Upload PDF/DOC/DOCX/TXT with background embedding generation |
| **API Keys** | Generate `gb-sk-*` prefixed API keys with bcrypt hashing |
| **Embeddable Widget** | Drop-in `<script>` tag chatbot for any website |
| **Admin Dashboard** | Real-time stats, billing, storage, system health |
| **Database Explorer** | Browse and manage all database tables directly |
| **Audit Trail** | Every admin action logged with user, entity, and metadata |

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Docker Compose                          │
├──────────────┬──────────────┬──────────────┬───────────────┤
│   Frontend   │   Backend    │  PostgreSQL  │    Redis      │
│  React/Vite  │   FastAPI    │  + pgvector  │  Stack        │
│  Port 3000   │  Port 8000   │  Port 5432   │  Port 6379   │
├──────────────┼──────────────┼──────────────┼───────────────┤
│ • React 19   │ • Python 3.13│ • Vector DB  │ • Sem. Cache  │
│ • React      │ • SQLAlchemy │ • Full-text  │ • Tool Cache  │
│   Router v7  │ • JWT Auth   │   search     │ • Failure     │
│ • Inter Font │ • RBAC       │ • UUID PKs   │   Queue       │
│ • FA Icons   │ • all-MiniLM │              │               │
│              │   -L6-v2     │              │               │
└──────────────┴──────────────┴──────────────┴───────────────┘
```

---

## 🚀 Quick Start

### Prerequisites
- [Docker](https://docs.docker.com/get-docker/) & Docker Compose
- An LLM API key (optional — simulation mode works without one)

### 1. Clone & Configure
```bash
git clone https://github.com/your-username/GlassBoxAi.git
cd GlassBoxAi
cp .env.example .env
# Edit .env — set SECRET_KEY and optionally OPENAI_API_KEY
```

### 2. Launch
```bash
docker compose up --build -d
```

### 3. Access
| Service | URL |
|---------|-----|
| **Admin Panel** | [http://localhost:3000](http://localhost:3000) |
| **Backend API** | [http://localhost:8000/docs](http://localhost:8000/docs) |
| **Redis Insight** | [http://localhost:8001](http://localhost:8001) |

### 4. Default Login
```
Email:    admin@glassbox.ai
Password: admin123
```
> ⚠️ Change the default password immediately after first login.

---

## 📁 Project Structure

```
GlassBoxAi/
├── code/
│   ├── backend/
│   │   └── app/
│   │       ├── core/           # Config, DB engine, security, ML model
│   │       ├── models/         # SQLAlchemy models (8 tables)
│   │       ├── routers/        # FastAPI endpoints (8 routers)
│   │       ├── schemas/        # Pydantic request/response schemas
│   │       └── services/       # Business logic (RAG, LLM, tools, cache)
│   ├── frontend-react/
│   │   └── src/
│   │       ├── api/            # Centralized API client
│   │       ├── components/     # AppShell, Toast, ProtectedRoute
│   │       ├── context/        # Auth context provider
│   │       └── pages/          # 11 page components
│   └── shared/
│       ├── prompts/            # LLM prompt templates
│       └── tools/              # Tool catalog definitions
├── docker-compose.yml
├── backend.Dockerfile
├── frontend.Dockerfile
├── requirements.txt
├── .env.example
└── README.md
```

---

## 🔌 API Reference

All endpoints require JWT authentication (except `/auth/login`).

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/auth/login` | OAuth2 password login → JWT |
| `GET` | `/auth/me` | Current user profile |
| `GET/PUT` | `/admin/settings/` | System configuration CRUD |
| `POST` | `/admin/settings/test-llm` | Test LLM connection |
| `GET/POST/DELETE` | `/admin/documents/` | Document management |
| `POST` | `/admin/documents/{id}/reprocess` | Re-run embeddings |
| `POST` | `/admin/rag/` | Execute RAG pipeline |
| `GET/POST/PUT/DELETE` | `/admin/tools/` | External tool CRUD |
| `POST` | `/admin/tools/{id}/test` | Test tool execution |
| `GET/POST/DELETE` | `/admin/tools/api-keys` | API key management |
| `GET` | `/admin/tools/billing` | Token usage & billing |
| `GET/DELETE` | `/admin/cache/` | Semantic cache management |
| `GET/DELETE` | `/admin/history/` | Chat history management |
| `GET` | `/admin/database/tables` | List all DB tables |
| `GET/DELETE` | `/admin/database/tables/{name}/rows` | Table data CRUD |
| `GET/POST` | `/admin/users/` | User management |
| `POST` | `/api/v1/chat` | Public API (API key auth) |

Full interactive docs: `http://localhost:8000/docs`

---

## 🤖 Embeddable Chat Widget

Add the chatbot to any website with a single script tag:

```html
<script
  src="http://localhost:3000/chatbot-widget.js"
  data-api-url="http://localhost:8000"
  data-api-key="gb-sk-your-key-here"
  data-title="Support Bot"
  data-accent="#3b82f6">
</script>
```

---

## ⚙️ Configuration

All settings are manageable from the Settings page. Key configurations:

| Setting | Default | Description |
|---------|---------|-------------|
| `llm_provider` | `simulation` | Active LLM: `openai`, `deepseek`, `huggingface`, `ollama`, `simulation` |
| `llm_temperature` | `0.7` | Response creativity (0.0–1.0) |
| `llm_max_tokens` | `1500` | Max tokens per response |
| `min_similarity_score` | `0.30` | Minimum vector similarity for retrieval |
| `semantic_cache_min_similarity` | `0.70` | Cache hit threshold |
| `prompt_mode` | `friendly` | AI persona: `friendly`, `strict`, `analysis` |
| `chunk_size` | `800` | Characters per text chunk |

---

## 🛡️ Security

- **JWT Authentication** with configurable expiration
- **Password hashing** via PBKDF2-SHA256
- **API key hashing** via bcrypt (only prefix stored in cleartext)
- **SSRF protection** on external tool URLs (blocks private IP ranges)
- **Role-based access** control (admin/user roles)
- **Audit logging** for all administrative actions
- **CORS** configured for production

---

## 📄 License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.

---

<div align="center">
  <p>Built with ❤️ using FastAPI, React, PostgreSQL, and Redis</p>
</div>
