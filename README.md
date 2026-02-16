# Discussion Forum

A full-stack discussion forum platform with real-time updates, role-based moderation, and a dedicated notifications microservice. Built with FastAPI, React, PostgreSQL, and Redis.

## Tech Stack

**Backend**

- Python 3.11, FastAPI 0.115
- SQLAlchemy 2.0 (async), Alembic migrations
- PostgreSQL 16 (production) / SQLite (development)
- Redis 7 (caching, pub/sub, event queuing)
- JWT authentication (python-jose, passlib + bcrypt)
- Pydantic 2.x for request/response validation

**Notifications Microservice**

- Standalone FastAPI service consuming domain events from Redis
- Pluggable queue backend (Redis or RabbitMQ)
- WebSocket publisher for real-time broadcast
- Retry mechanism with dead letter queue

**Frontend**

- React 18, TypeScript 5.3, Vite 5
- Tailwind CSS 3.4
- TanStack Query v5, Zustand, React Router v6
- Axios, DOMPurify, Marked (markdown rendering)

**Infrastructure**

- Docker & Docker Compose (multi-stage builds)
- Nginx 1.27 (frontend static serving)
- GitHub Actions CI (linting, type checking, security scan, tests)

## Features

- **Authentication** — Register, login, JWT refresh, password reset, email verification
- **Threads** — CRUD with tagging, sorting, filtering, and like counts
- **Comments** — Nested tree structure (up to 5 levels), replies, edits, soft delete
- **Likes** — Toggle likes on threads and comments with pagination
- **@Mentions** — Mention users in comments with autocomplete search
- **Search** — Full-text search with tag, author, and date range filters
- **Real-time updates** — WebSocket rooms per thread and per user, Redis pub/sub for multi-instance broadcast
- **Notifications** — Dedicated microservice handling `thread.created`, `comment.created`, `comment.replied`, `user.mentioned`, `like.toggled` events
- **Moderation** — Queue-based content review workflow for moderators
- **Admin** — User management, role assignment (member / moderator / admin)
- **RBAC** — Role-based access control across all endpoints

## Project Structure

```
├── app/                          # Backend application
│   ├── api/v1/                   # Route handlers
│   │   ├── admin/                #   Admin endpoints
│   │   ├── auth/                 #   Auth endpoints
│   │   ├── comments/             #   Comment endpoints
│   │   ├── moderator/            #   Moderation endpoints
│   │   ├── search/               #   Search endpoints
│   │   ├── threads/              #   Thread endpoints
│   │   ├── users/                #   User endpoints
│   │   └── websocket/            #   WebSocket endpoints
│   ├── core/                     # Config, security, dependencies, Redis client
│   ├── events/                   # Domain event broker, observers, publisher
│   ├── middleware/               # Exception handling, request logging
│   ├── models/                   # SQLAlchemy models
│   ├── repositories/             # Data access layer
│   ├── schemas/                  # Pydantic request/response schemas
│   ├── services/                 # Business logic layer
│   ├── utils/                    # Helpers, decorators, validators
│   ├── websocket/                # WebSocket manager, event dispatcher
│   └── main.py                   # App factory
│
├── notifications_service/        # Notifications microservice
│   ├── consumers/                # Redis / RabbitMQ consumers
│   ├── handlers/                 # Event handlers (thread, comment, reply, mention, like)
│   ├── models/                   # Notification models
│   ├── repositories/             # Notification data access
│   ├── utils/                    # Config, auth, DB, WebSocket publisher
│   └── app.py                    # Service entry point
│
├── frontend/                     # React SPA
│   ├── src/                      # Components, pages, hooks, API clients
│   ├── nginx.conf                # Production Nginx config
│   └── Dockerfile                # Frontend build
│
├── alembic/                      # Database migrations
├── tests/                        # Test suite
├── docker/                       # Backend Dockerfile
├── docker-compose.yml            # Full stack (production)
├── docker-compose.dev.yml        # Redis only (local dev)
└── main.py                       # Uvicorn entry point
```

## Environment Variables

Copy the example file and adjust values:

```bash
cp .env.example .env
```

| Variable | Description | Default |
|----------|-------------|---------|
| `APP_ENV` | Environment (`dev` / `prod` / `test`) | `dev` |
| `DATABASE_URL` | Database connection string | `sqlite:///./discussion_form_dev.db` |
| `JWT_SECRET` | Secret key for JWT signing | `change-me` |
| `JWT_ALGORITHM` | JWT algorithm | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access token TTL | `30` |
| `REDIS_URL` | Redis URL (pub/sub, caching) | `redis://localhost:6379/0` |
| `NOTIFICATIONS_DATABASE_URL` | Notifications service DB | `sqlite:///./discussion_form_dev.db` |
| `NOTIFY_QUEUE_BACKEND` | Queue backend (`redis` / `rabbitmq`) | `redis` |
| `NOTIFY_REDIS_URL` | Redis URL for event queue | `redis://localhost:6379/1` |
| `NOTIFY_SUBSCRIBED_TOPICS` | Comma-separated event topics | `thread.created,comment.created,...` |
| `CORS_ALLOW_ORIGINS` | Allowed CORS origins | `http://localhost:3000,http://localhost:5173` |
| `LOG_LEVEL` | Logging level | `DEBUG` |

For Docker deployment, see `.env.docker.example` which includes PostgreSQL and container networking settings.

## Getting Started

### Prerequisites

- Python 3.11+
- Node.js 20+
- Redis 7+
- PostgreSQL 16+ (production) or SQLite (development)

### Docker Setup

```bash
# Copy environment file
cp .env.docker.example .env.docker

# Start all services
docker compose up --build
```

Services will be available at:
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- Notifications API: http://localhost:8001
- API Docs: http://localhost:8000/docs

### Manual Setup

**1. Backend**

```bash
# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
.venv\Scripts\activate     # Windows

# Install dependencies
pip install -r requirements.txt

# Copy and configure environment
cp .env.example .env

# Start Redis (required)
# Using docker-compose.dev.yml:
docker compose -f docker-compose.dev.yml up -d

# Run database migrations
alembic upgrade head

# Start the backend
python main.py
```

**2. Notifications Microservice**

```bash
# From the project root, with the same virtual environment:
python -m uvicorn notifications_service.app:app --host 127.0.0.1 --port 8001 --reload
```

**3. Frontend**

```bash
cd frontend
npm install
npm run dev
```

The frontend dev server runs at http://localhost:3000 and proxies `/api` requests to the backend.

## Database Migrations

```bash
# Apply all migrations
alembic upgrade head

# Create a new migration
alembic revision --autogenerate -m "description"

# Rollback one migration
alembic downgrade -1

# View migration history
alembic history
```

## API Documentation

Once the backend is running, interactive API docs are available at:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

### Key Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/v1/auth/register` | Register a new user |
| `POST` | `/api/v1/auth/login` | Login (OAuth2 password flow) |
| `POST` | `/api/v1/auth/refresh` | Refresh access token |
| `GET` | `/api/v1/threads` | List threads |
| `POST` | `/api/v1/threads` | Create thread |
| `GET` | `/api/v1/threads/{id}` | Get thread detail |
| `POST` | `/api/v1/threads/{id}/comments` | Add comment |
| `POST` | `/api/v1/threads/{id}/like` | Like thread |
| `GET` | `/api/v1/search/threads` | Search threads |
| `GET` | `/api/v1/users/me` | Current user profile |
| `PUT` | `/api/v1/users/me/password` | Change password |
| `WS` | `/ws/threads/{id}` | Thread real-time updates |
| `WS` | `/ws/user` | User notifications |

### WebSocket Connection

```javascript
const ws = new WebSocket("ws://localhost:8000/ws/threads/{thread_id}?token=<JWT>");
```

## Testing

```bash
# Run all tests
python -m pytest

# Run with verbose output
python -m pytest -v

# Run a specific test file
python -m pytest tests/unit/test_services.py

# Run with coverage report
python -m pytest --cov=app.repositories --cov-report=term-missing
```

The project requires a minimum of 90% test coverage on the repository layer.

## Code Quality

```bash
# Install dev dependencies
pip install -r requirements-dev.txt

# Formatting
black --check --line-length 100 app/ tests/
isort --check --profile black --line-length 100 app/ tests/

# Linting
flake8 app/ tests/
pylint app/ notifications_service/

# Type checking
mypy app/

# Security scan
bandit -r app/ -x tests/,alembic/
```

## Deployment

For production deployment:

1. Set `APP_ENV=prod` and configure a strong `JWT_SECRET`
2. Use PostgreSQL as the database backend
3. Run migrations: `alembic upgrade head`
4. Use `docker compose up -d` with `.env.docker` configured
5. Place a reverse proxy (e.g., Nginx, Caddy) in front for TLS termination

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/your-feature`
3. Make your changes and ensure tests pass
4. Run the linters: `black`, `isort`, `flake8`, `mypy`
5. Commit with a descriptive message
6. Open a pull request against `main`

## License

This project is provided as-is for educational and portfolio purposes.
