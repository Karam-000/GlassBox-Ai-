# GlassBox AI — Hardware Requirements & Sizing Guide

This document outlines the recommended hardware configurations for the GlassBox AI system based on the expected volume of requests and the deployment architecture. 

The application utilizes a lightweight microservice footprint (FastAPI, Redis, PostgreSQL), but memory usage will scale depending on how the AI pipeline is configured (remote LLMs vs. local embedded vectorization vs. fully local LLM inferencing).

## 1. Cloud / External LLM Topology (Recommended)
This architecture relies on external APIs (e.g., DeepSeek, OpenAI, or a remote HuggingFace endpoint) for generating text, while relying on the internal container stack strictly for database management, web serving, and semantic request caching.

*In this configuration, embedding generation (`sentence-transformers`) runs natively on the backend container utilizing the CPU.*

### Minimum Viable Production (Up to 10 RPS)
- **CPU**: 2 vCPUs (x86_64 or ARM64)
- **RAM**: 4 GB (2 GB mapped for FastAPI + vectoring overhead, 1 GB for Postgres/Redis)
- **Storage**: 20 GB SSD
- **GPU**: None required

### Medium Scale (10 - 50 RPS)
- **CPU**: 4 vCPUs
- **RAM**: 8 GB
- **Storage**: 40 GB NVMe SSD (Optimizes pgvector retrieval speeds)
- **GPU**: None required
- **Notes**: Configure Gunicorn to run at least 4 workers, and adjust connection pooling inside `database.py`.

### Large Scale Enterprise (50+ RPS)
- **CPU**: 8+ vCPUs
- **RAM**: 16 GB+
- **Storage**: 100 GB+ NVMe SSD
- **Infrastructure**: Consider segregating PostgreSQL (`pgvector`) and Redis into managed external clusters (e.g., AWS RDS, ElastiCache) rather than maintaining them as local container nodes.

---

## 2. Fully Local Topology (With Ollama)
If you are running the system entirely air-gapped or localized with **Ollama** deployed alongside the GlassBox AI containers (e.g., using `qwen2.5:1.5b-instruct` or `llama3-8b`), hardware requirements increase significantly as inferencing is performed on-host.

### Edge / Testing Environment (Smaller Models - e.g., 1.5B Parameter)
*Capable of running `qwen2.5:1.5b-instruct` or `phi-3-mini` entirely on CPU or integrated graphics.*
- **CPU**: 4 vCPUs minimum
- **RAM**: 8 GB Minimum (12 GB Recommended to prevent swapping)
- **Storage**: 40 GB SSD
- **GPU**: None strictly required, though Inference speed will be 10x faster with an entry-level discrete GPU (e.g., GTX 1660 / RTX 3050).

### Standard Production (Larger Models - e.g., 8B Parameter)
*Capable of running `llama3:8b` or `mistral-nemo`.*
- **CPU**: 6-8 vCPUs 
- **RAM**: 16 GB System Memory Minimum
- **Storage**: 100 GB NVMe SSD
- **GPU**: Dedicated Nvidia GPU with **at least 8GB of VRAM** (e.g., RTX 3060, RTX 4060, or A10g). Running an 8B model via CPU alone will result in severe latency for end users.

---

## Storage Footprint Estimations

- **Chat History & Audit Logs**: Negligible. 1 million messages consume approximately \~500 MB of storage.
- **Vector Storage (pgvector)**: 
  - Each document chunk is embedded into a 384-dimensional vector. 
  - 1,000 PDF pages equate to roughly 10,000 chunks.
  - 10,000 chunks occupy roughly ~15 MB to ~25 MB of database storage (including indexing overhead).
  - Storage footprint is extremely lean. The container volume limits will easily handle hundreds of thousands of documents before needing scaling.

## Common Bottlenecks

1. **Vector Processing Constraints**: During massive document uploads, the `sentence-transformers` CPU pipeline acts as a bottleneck. Uploading a 5,000-page PDF will max out a 2-core CPU during embedding generation. 
2. **PostgreSQL Connection Exhaustion**: If user traffic spikes unexpectedly above pool limits, queries will bottleneck.
3. **LLM Concurrency Limits**: The core code utilizes an `asyncio.Semaphore(20)` limiting simultaneous external API requests to 20 to prevent rate-limiting from standard tier API providers. Scale this up if utilizing Enterprise-tier LLM subscriptions.
