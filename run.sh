#!/usr/bin/env bash
# run.sh — GlassBox AI one-command launcher (macOS / Linux)
#
#   ./run.sh           # build + start everything (database, backend, frontend, redis)
#   ./run.sh down      # stop and remove containers
#   ./run.sh logs      # follow logs
#
# Everything is provisioned automatically on first start:
#   - PostgreSQL + pgvector database is created
#   - Tables, default admin, and system settings are seeded by the backend
#   - Default login:  admin@glassbox.ai  /  admin123
set -euo pipefail

cmd="${1:-up}"

if [ "$cmd" = "down" ]; then
  docker compose down
  exit 0
fi
if [ "$cmd" = "logs" ]; then
  docker compose logs -f
  exit 0
fi

# Seed a .env with a unique SECRET_KEY on first run.
if [ ! -f .env ]; then
  cp .env.example .env
  key="$(LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom | head -c 48)"
  if sed --version >/dev/null 2>&1; then
    sed -i "s/^SECRET_KEY=.*/SECRET_KEY=${key}/" .env       # GNU sed
  else
    sed -i '' "s/^SECRET_KEY=.*/SECRET_KEY=${key}/" .env     # BSD/macOS sed
  fi
  echo "Created .env with a generated SECRET_KEY."
fi

echo "Starting GlassBox AI (this builds images on first run)..."
docker compose up --build -d

cat <<EOF

GlassBox AI is starting up.
  Admin Panel : http://localhost:3000
  Backend API : http://localhost:8000/docs
  Login       : admin@glassbox.ai / admin123

Follow logs with:  ./run.sh logs
EOF
