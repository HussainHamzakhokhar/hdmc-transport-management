# HDMC stack startup helper (Windows)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "Starting HDMC stack..."
Write-Host "This may take several minutes on first run."
docker compose up -d --build
if ($LASTEXITCODE -ne 0) {
    Write-Error "docker compose up failed with exit code $LASTEXITCODE"
    exit $LASTEXITCODE
}

$healthUrl = "http://localhost:8000/docs"
$maxAttempts = 18   # 3 minutes at 10s intervals
$attempt = 0
$ready = $false

Write-Host "Waiting for backend at $healthUrl ..."

while ($attempt -lt $maxAttempts -and -not $ready) {
    $attempt++
    try {
        $response = Invoke-WebRequest -Uri $healthUrl -UseBasicParsing -TimeoutSec 5 -ErrorAction Stop
        if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 400) {
            $ready = $true
            break
        }
    } catch {
        # Backend not ready yet
    }

    if (-not $ready) {
        Write-Host "  Attempt $attempt/$maxAttempts — backend not ready, retrying in 10s..."
        Start-Sleep -Seconds 10
    }
}

if (-not $ready) {
    Write-Error "Backend did not become ready within 3 minutes. Check logs: docker compose logs backend"
    exit 1
}

Write-Host "Backend is up. Running migrations and seed data..."
docker compose exec -T backend alembic upgrade head
if ($LASTEXITCODE -ne 0) {
    Write-Error "alembic upgrade head failed with exit code $LASTEXITCODE"
    exit $LASTEXITCODE
}

docker compose exec -T backend python -m app.seed.demo_data
if ($LASTEXITCODE -ne 0) {
    Write-Error "demo_data seed failed with exit code $LASTEXITCODE"
    exit $LASTEXITCODE
}

Write-Host ""
Write-Host "HDMC stack is ready!"
Write-Host "  Frontend:  http://localhost:3000"
Write-Host "  API docs:  http://localhost:8000/api/docs"
Write-Host ""
Write-Host "Demo login:  admin@hdmc.pk / Admin@1234"
