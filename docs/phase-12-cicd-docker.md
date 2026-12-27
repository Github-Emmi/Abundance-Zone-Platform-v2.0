# Phase 12 — CI/CD & Docker

> **Abundance Zone Youth Management Platform**
> CI/CD: GitHub Actions | Containerization: Docker | Local Dev: docker-compose

---

## 1. Repository Structure

```
abundance-zone-platform/
├── frontend/              # Next.js app
├── backend/               # FastAPI app
├── .github/
│   └── workflows/
│       ├── frontend-ci.yml    # Lint, type-check, test (PR)
│       ├── backend-ci.yml     # Lint, type-check, test (PR)
│       ├── frontend-deploy.yml # Deploy to Vercel (main branch)
│       └── backend-deploy.yml  # Deploy to Render (main branch)
├── docker-compose.yml     # Local development stack
└── Makefile               # Root-level shortcuts
```

---

## 2. Docker — Backend

### `backend/Dockerfile`

```dockerfile
# Stage 1: Build dependencies
FROM python:3.12-slim AS builder

WORKDIR /build

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    libmagic1 \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --upgrade pip && pip install --no-cache-dir -r requirements.txt

# Stage 2: Production image (minimal)
FROM python:3.12-slim AS runner

WORKDIR /app

# Runtime system deps only
RUN apt-get update && apt-get install -y --no-install-recommends \
    libmagic1 \
    && rm -rf /var/lib/apt/lists/*

# Copy installed packages from builder
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy app code
COPY app/ ./app/
COPY alembic/ ./alembic/
COPY alembic.ini .
COPY prisma/ ./prisma/

# Non-root user for security
RUN useradd -m -u 1001 appuser && chown -R appuser:appuser /app
USER appuser

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
```

### `backend/.dockerignore`

```
__pycache__/
*.pyc
*.pyo
.env
.env.*
!.env.example
tests/
.pytest_cache/
htmlcov/
.coverage
*.egg-info/
dist/
.git/
.gitignore
README.md
Makefile
```

---

## 3. Docker Compose (Local Development)

```yaml
# docker-compose.yml (at repo root)
version: "3.9"

services:

  # ─── PostgreSQL ───────────────────────────────────────────────
  postgres:
    image: postgres:16-alpine
    restart: unless-stopped
    environment:
      POSTGRES_DB: abundance_zone
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: localpassword
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 10s
      timeout: 5s
      retries: 5

  # ─── Redis ───────────────────────────────────────────────────
  redis:
    image: redis:7-alpine
    restart: unless-stopped
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 5s
      retries: 3

  # ─── FastAPI Backend ─────────────────────────────────────────
  backend:
    build:
      context: ./backend
      target: builder  # Use builder stage (includes dev deps)
    volumes:
      - ./backend:/app  # Hot reload in development
    ports:
      - "8000:8000"
    environment:
      ENVIRONMENT: development
      DEBUG: "true"
      DATABASE_URL: postgresql://postgres:localpassword@postgres:5432/abundance_zone
      REDIS_URL: redis://redis:6379/0
    env_file:
      - ./backend/.env
    command: uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy

  # ─── Celery Worker ───────────────────────────────────────────
  celery-worker:
    build:
      context: ./backend
      target: builder
    volumes:
      - ./backend:/app
    env_file:
      - ./backend/.env
    environment:
      DATABASE_URL: postgresql://postgres:localpassword@postgres:5432/abundance_zone
      REDIS_URL: redis://redis:6379/0
    command: celery -A app.tasks.celery_app worker --loglevel=info
    depends_on:
      - backend
      - redis

  # ─── Celery Beat ────────────────────────────────────────────
  celery-beat:
    build:
      context: ./backend
      target: builder
    volumes:
      - ./backend:/app
    env_file:
      - ./backend/.env
    environment:
      DATABASE_URL: postgresql://postgres:localpassword@postgres:5432/abundance_zone
      REDIS_URL: redis://redis:6379/0
    command: celery -A app.tasks.celery_app beat --loglevel=info
    depends_on:
      - celery-worker

volumes:
  postgres_data:
  redis_data:
```

---

## 4. GitHub Actions — Backend CI (`backend-ci.yml`)

```yaml
# .github/workflows/backend-ci.yml
name: Backend CI

on:
  pull_request:
    paths:
      - "backend/**"
      - ".github/workflows/backend-ci.yml"

jobs:
  lint-and-test:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: backend

    services:
      postgres:
        image: postgres:16-alpine
        env:
          POSTGRES_DB: test_db
          POSTGRES_USER: postgres
          POSTGRES_PASSWORD: testpassword
        ports:
          - 5432:5432
        options: >-
          --health-cmd pg_isready
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5

      redis:
        image: redis:7-alpine
        ports:
          - 6379:6379
        options: >-
          --health-cmd "redis-cli ping"
          --health-interval 10s
          --health-timeout 5s
          --health-retries 3

    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: "pip"

      - name: Install dependencies
        run: pip install -r requirements.txt -r requirements-dev.txt

      - name: Lint with Ruff
        run: ruff check app/

      - name: Type check with mypy
        run: mypy app/ --ignore-missing-imports

      - name: Security audit
        run: pip-audit

      - name: Run tests
        env:
          ENVIRONMENT: testing
          DATABASE_URL: postgresql://postgres:testpassword@localhost:5432/test_db
          REDIS_URL: redis://localhost:6379/0
          JWT_SECRET_KEY: test-secret-key-for-ci-only-not-production
          JWT_REFRESH_SECRET_KEY: test-refresh-secret-key-for-ci-only
          OPENAI_API_KEY: dummy-key-for-tests
          GOOGLE_AI_API_KEY: dummy-key-for-tests
          RESEND_API_KEY: dummy-key-for-tests
          TWILIO_ACCOUNT_SID: dummy-sid
          TWILIO_AUTH_TOKEN: dummy-token
          CLOUDINARY_CLOUD_NAME: dummy
          CLOUDINARY_API_KEY: dummy
          CLOUDINARY_API_SECRET: dummy
        run: pytest tests/ -v --cov=app --cov-report=xml --cov-fail-under=70

      - name: Upload coverage
        uses: codecov/codecov-action@v4
        with:
          token: ${{ secrets.CODECOV_TOKEN }}
          files: coverage.xml
```

---

## 5. GitHub Actions — Backend Deploy (`backend-deploy.yml`)

```yaml
# .github/workflows/backend-deploy.yml
name: Backend Deploy

on:
  push:
    branches: [main]
    paths:
      - "backend/**"
      - "prisma/**"

jobs:
  migrate-and-deploy:
    runs-on: ubuntu-latest
    environment: production

    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install Prisma CLI
        run: npm install -g prisma

      - name: Run database migrations
        env:
          # Direct connection for migrations (not pooler)
          DATABASE_URL: ${{ secrets.PRODUCTION_DIRECT_DATABASE_URL }}
        working-directory: backend
        run: npx prisma migrate deploy

      - name: Deploy to Render
        uses: johnbeynon/render-deploy-action@v0.0.8
        with:
          service-id: ${{ secrets.RENDER_SERVICE_ID }}
          api-key: ${{ secrets.RENDER_API_KEY }}
          wait-for-success: true
```

---

## 6. GitHub Actions — Frontend CI (`frontend-ci.yml`)

```yaml
# .github/workflows/frontend-ci.yml
name: Frontend CI

on:
  pull_request:
    paths:
      - "frontend/**"
      - ".github/workflows/frontend-ci.yml"

jobs:
  lint-and-typecheck:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: frontend

    steps:
      - uses: actions/checkout@v4

      - name: Setup Node.js
        uses: actions/setup-node@v4
        with:
          node-version: "20"
          cache: "npm"
          cache-dependency-path: frontend/package-lock.json

      - name: Install dependencies
        run: npm ci

      - name: Type check
        run: npx tsc --noEmit

      - name: Lint
        run: npm run lint

      - name: Security audit
        run: npm audit --audit-level=high

      - name: Build (validates no build errors)
        run: npm run build
        env:
          NEXT_PUBLIC_API_URL: https://api.abundancezone.org
          NEXT_PUBLIC_APP_URL: https://app.abundancezone.org
```

---

## 7. GitHub Actions — Frontend Deploy (`frontend-deploy.yml`)

```yaml
# .github/workflows/frontend-deploy.yml
name: Frontend Deploy

on:
  push:
    branches: [main]
    paths:
      - "frontend/**"

jobs:
  deploy:
    runs-on: ubuntu-latest
    environment: production

    steps:
      - uses: actions/checkout@v4

      - name: Deploy to Vercel
        uses: amondnet/vercel-action@v25
        with:
          vercel-token: ${{ secrets.VERCEL_TOKEN }}
          vercel-org-id: ${{ secrets.VERCEL_ORG_ID }}
          vercel-project-id: ${{ secrets.VERCEL_PROJECT_ID }}
          working-directory: frontend
          vercel-args: "--prod"
```

---

## 8. Required GitHub Secrets

| Secret | Used In | Value |
|--------|---------|-------|
| `PRODUCTION_DIRECT_DATABASE_URL` | backend-deploy | Supabase direct PostgreSQL URL |
| `RENDER_API_KEY` | backend-deploy | Render API key |
| `RENDER_SERVICE_ID` | backend-deploy | Render web service ID |
| `VERCEL_TOKEN` | frontend-deploy | Vercel personal access token |
| `VERCEL_ORG_ID` | frontend-deploy | Vercel organization ID |
| `VERCEL_PROJECT_ID` | frontend-deploy | Vercel project ID |
| `CODECOV_TOKEN` | backend-ci | Codecov upload token |

Set in: GitHub → Repository → Settings → Secrets and variables → Actions

---

## 9. Branch Strategy

```
main          — production code, protected branch
  └─ staging  — staging environment (optional)
       └─ feature/xyz — feature branches
            └─ PR → merge to main → triggers deploy
```

**Branch protection rules for `main`:**
- Require PR before merging
- Require CI to pass (both frontend and backend CI)
- Require 1 reviewer
- No force pushes

---

## 10. Rollback Strategy

### Backend (Render)
1. Render Dashboard → Web Service → Deploys
2. Find last good deploy → **Rollback to this deploy**
3. Render re-deploys the previous Docker image instantly (~30 seconds)

### Database Rollbacks
```bash
# If migration needs to be reverted (only works for reversible migrations)
# Use direct connection
export DATABASE_URL="postgresql://postgres:[PASSWORD]@db.[REF].supabase.co:5432/postgres"
npx prisma migrate resolve --rolled-back [migration_name]
```

> **Important:** Always write reversible migrations. Avoid destructive column drops without a transition period.

### Frontend (Vercel)
1. Vercel Dashboard → Project → Deployments
2. Find last good deployment → **Promote to Production**

---

## 11. Local Development Quick Start

```bash
# 1. Clone the repository
git clone https://github.com/your-org/abundance-zone-platform.git
cd abundance-zone-platform

# 2. Set up backend env
cp backend/.env.example backend/.env
# Edit backend/.env with your local values

# 3. Start the full stack
docker-compose up -d

# 4. Run migrations
docker-compose exec backend npx prisma migrate deploy

# 5. Seed the database
docker-compose exec backend python -m app.scripts.seed

# 6. Start frontend (separate terminal)
cd frontend && npm install && npm run dev

# Access points:
#   Frontend:   http://localhost:3000
#   Backend:    http://localhost:8000
#   API Docs:   http://localhost:8000/docs
#   pgAdmin:    (use any Postgres client with localhost:5432)
```
