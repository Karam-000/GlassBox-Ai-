# run.ps1 — GlassBox AI one-command launcher (Windows / PowerShell)
#
#   .\run.ps1            # build + start everything (database, backend, frontend, redis)
#   .\run.ps1 -Down      # stop and remove containers
#   .\run.ps1 -Logs      # follow logs
#
# Everything is provisioned automatically on first start:
#   - PostgreSQL + pgvector database is created
#   - Tables, default admin, and system settings are seeded by the backend
#   - Default login:  admin@glassbox.ai  /  admin123
param(
    [switch]$Down,
    [switch]$Logs
)

$ErrorActionPreference = "Stop"

if ($Down) {
    docker compose down
    exit $LASTEXITCODE
}
if ($Logs) {
    docker compose logs -f
    exit $LASTEXITCODE
}

# Seed a .env with a SECRET_KEY on first run (compose has a fallback, but a
# unique key is better even for local use).
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    $key = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 48 | ForEach-Object { [char]$_ })
    (Get-Content ".env") -replace "SECRET_KEY=.*", "SECRET_KEY=$key" | Set-Content ".env"
    Write-Host "Created .env with a generated SECRET_KEY." -ForegroundColor Green
}

Write-Host "Starting GlassBox AI (this builds images on first run)..." -ForegroundColor Cyan
docker compose up --build -d

Write-Host ""
Write-Host "GlassBox AI is starting up." -ForegroundColor Green
Write-Host "  Admin Panel : http://localhost:3000"
Write-Host "  Backend API : http://localhost:8000/docs"
Write-Host "  Login       : admin@glassbox.ai / admin123"
Write-Host ""
Write-Host "Follow logs with:  .\run.ps1 -Logs"
