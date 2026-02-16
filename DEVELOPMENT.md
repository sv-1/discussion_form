# Development Setup Instructions

## Prerequisites
- Docker Desktop installed and running
- Python 3.11+ installed
- Node.js 18+ installed

## Quick Start

### 1. Start Redis (Required)
```powershell
# In the project root directory
.\start-dev.ps1
```

Or manually:
```powershell
docker-compose -f docker-compose.dev.yml up -d
```

### 2. Start Backend
```powershell
# In the project root directory
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Backend will be available at: http://localhost:8000

### 3. Start Notifications Service
```powershell
# In a new terminal
python -m uvicorn notifications_service.main:app --reload --host 0.0.0.0 --port 8001
```

Notifications service will be available at: http://localhost:8001

### 4. Start Frontend
```powershell
# In a new terminal
cd frontend
npm install  # First time only
npm run dev
```

Frontend will be available at: http://localhost:3000

## Verify Setup

### Check Redis is Running
```powershell
docker ps
# Should show redis container running
```

### Check Backend Health
```powershell
curl http://localhost:8000/health
# Should return: {"status":"ok",...}
```

### Check Notifications Health
```powershell
curl http://localhost:8001/health
# Should return: {"status":"ok",...}
```

### Check Frontend
Open browser: http://localhost:3000

## Stop Development Environment

```powershell
.\stop-dev.ps1
```

Or manually:
```powershell
docker-compose -f docker-compose.dev.yml down
```

## Troubleshooting

### Redis Connection Error
If backend shows Redis connection errors:
1. Check Docker is running: `docker ps`
2. Check Redis container: `docker logs discussion-form-redis-1`
3. Restart Redis: `docker-compose -f docker-compose.dev.yml restart`

### Port Already in Use
- Backend (8000): Stop any other process using port 8000
- Frontend (3000): Kill the existing frontend dev server
- Redis (6379): Stop any local Redis instance

### Database Errors
This project reads environment variables from `.env`.

Default template (`.env.example`) uses SQLite:
- `DATABASE_URL=sqlite:///./discussion_form_dev.db`
- `NOTIFICATIONS_DATABASE_URL=sqlite:///./discussion_form_dev.db`

If your `.env` uses PostgreSQL, make sure your local PostgreSQL instance is running and reachable.

To reset SQLite database:
```powershell
rm discussion_form_dev.db
python -m alembic upgrade head
```

## Environment Variables

Runtime setup (`.env`):
- **DATABASE_URL**: Main backend database (SQLite or PostgreSQL)
- **NOTIFICATIONS_DATABASE_URL**: Notifications service database
- **REDIS_URL**: Redis for pub/sub and websocket state
- **REDIS_QUEUE_URL**: Redis queue endpoint
- **CORS_ALLOW_ORIGINS**: Allowed frontend origins
- **LOG_LEVEL**: Service log verbosity

Use `.env.example` as the starting template.

Frontend setup (`frontend/.env`):
- **VITE_API_BASE_URL**: Backend base URL
- **VITE_NOTIFICATIONS_API_BASE_URL**: Notifications service base URL
- **VITE_WS_BASE_URL**: WebSocket base URL (backend)

## Development URLs

- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/health
- **Notifications API**: http://localhost:8001
- **Notifications Docs**: http://localhost:8001/docs

## What's Running Where

| Service | Type | Port | Container |
|---------|------|------|-----------|
| Frontend | Node/React | 3000 | No (local) |
| Backend | FastAPI | 8000 | No (local) |
| Notifications | FastAPI | 8001 | No (local) |
| Database | SQLite or PostgreSQL | N/A | Depends on `DATABASE_URL` |
| Redis | Docker | 6379 | Yes (Docker) |

## Next Steps

1. Register a user: http://localhost:3000/register
2. Login: http://localhost:3000/login
3. Create threads and comments
4. Test real-time WebSocket updates (open in 2 tabs)
