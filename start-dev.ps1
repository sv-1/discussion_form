# Discussion Forum - Development Setup Script
# Run this script to start Redis and the backend server

Write-Host "=== Discussion Forum Development Setup ===" -ForegroundColor Cyan
Write-Host ""

# Check if Docker is running
Write-Host "Checking Docker..." -ForegroundColor Yellow
try {
    docker ps | Out-Null
    Write-Host "✓ Docker is running" -ForegroundColor Green
} catch {
    Write-Host "✗ Docker is not running. Please start Docker Desktop first." -ForegroundColor Red
    exit 1
}

Write-Host ""

# Start Redis container
Write-Host "Starting Redis container..." -ForegroundColor Yellow
docker-compose -f docker-compose.dev.yml up -d

if ($LASTEXITCODE -eq 0) {
    Write-Host "✓ Redis started successfully" -ForegroundColor Green
} else {
    Write-Host "✗ Failed to start Redis" -ForegroundColor Red
    exit 1
}

Write-Host ""

# Wait for Redis to be healthy
Write-Host "Waiting for Redis to be ready..." -ForegroundColor Yellow
$maxAttempts = 10
$attempt = 0
while ($attempt -lt $maxAttempts) {
    $healthStatus = docker inspect --format='{{.State.Health.Status}}' discussion-form-redis-1 2>$null
    if ($healthStatus -eq "healthy") {
        Write-Host "✓ Redis is healthy and ready" -ForegroundColor Green
        break
    }
    $attempt++
    Start-Sleep -Seconds 1
    Write-Host "  Attempt $attempt/$maxAttempts..." -ForegroundColor Gray
}

if ($attempt -eq $maxAttempts) {
    Write-Host "✗ Redis did not become healthy in time" -ForegroundColor Red
    Write-Host "  Check logs with: docker logs discussion-form-redis-1" -ForegroundColor Yellow
    exit 1
}

Write-Host ""
Write-Host "=== Environment Ready ===" -ForegroundColor Green
Write-Host ""
Write-Host "Now you can:" -ForegroundColor Cyan
Write-Host "1. Start backend:  python -m uvicorn app.main:app --reload" -ForegroundColor White
Write-Host "2. Start notifications service: python -m uvicorn notifications_service.main:app --reload --port 8001" -ForegroundColor White
Write-Host "3. Start frontend: cd frontend && npm run dev" -ForegroundColor White
Write-Host ""
Write-Host "To stop Redis later, run:" -ForegroundColor Yellow
Write-Host "  docker-compose -f docker-compose.dev.yml down" -ForegroundColor White
