# HDMC stack shutdown helper (Windows)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "Stopping HDMC stack..."
docker compose down
if ($LASTEXITCODE -ne 0) {
    Write-Error "docker compose down failed with exit code $LASTEXITCODE"
    exit $LASTEXITCODE
}

Write-Host "HDMC stack stopped."
