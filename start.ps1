# ============================================================
# Multi-Agent Financial Investigation Platform - Launcher
# Run from project root in PowerShell: .\start.ps1
# ============================================================

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

Write-Host ""
Write-Host "======================================" -ForegroundColor Cyan
Write-Host " Financial Investigation Platform" -ForegroundColor Cyan
Write-Host "======================================" -ForegroundColor Cyan
Write-Host ""

# Verify poetry is available
if (-not (Get-Command poetry -ErrorAction SilentlyContinue)) {
    Write-Host "ERROR: poetry not found. Make sure Anaconda/conda is activated." -ForegroundColor Red
    exit 1
}

# Show which Python/env will be used
Write-Host "Python environment:" -ForegroundColor Yellow
poetry env info --path
Write-Host ""

# Init the database if it doesn't exist yet
$dbPath = "data\investigations.db"
if (-not (Test-Path $dbPath)) {
    Write-Host "Initializing database..." -ForegroundColor Yellow
    poetry run python init_database.py
    Write-Host ""
}

# Start the API in the background
Write-Host "Starting API server at http://localhost:8000 ..." -ForegroundColor Green
Write-Host "Press Ctrl+C to stop." -ForegroundColor Gray
Write-Host ""

poetry run python start_api.py
