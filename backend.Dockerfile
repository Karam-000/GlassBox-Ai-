FROM python:3.13-slim

WORKDIR /app

# Install system dependencies (needed for some python packages)
RUN apt-get update && apt-get install -y \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements from the root context
COPY requirements.txt .

# Pre-install CPU-only torch natively, and enforce the CPU index for requirements to prevent fallback CUDA downloads
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu

# Copy the app code
COPY code/backend/app ./app

# Expose port
EXPOSE 8000

# Run the application across multiple worker processes to use more than one CPU
# core. UVICORN_WORKERS is read at runtime (shell form so the env var expands);
# default 2. NOTE: the embedding model is loaded once PER worker, so raising this
# increases RAM roughly linearly — size it to your host's cores AND memory.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers ${UVICORN_WORKERS:-2}"]
