# Phase 08 — Backend Architecture

> **Abundance Zone Youth Management Platform**
> Framework: FastAPI | Language: Python 3.12+ | Architecture: Clean Architecture + Modular Monolith

---

## 1. Complete Backend Folder Structure

```
backend/
├── app/
│   ├── main.py                         # FastAPI app factory
│   ├── core/
│   │   ├── config.py                   # Pydantic Settings
│   │   ├── database.py                 # Async engine + session factory
│   │   ├── redis.py                    # Redis client
│   │   └── exceptions.py              # Custom exception classes
│   │
│   ├── api/
│   │   ├── deps.py                     # FastAPI dependencies (auth, db, etc.)
│   │   ├── middleware/
│   │   │   ├── auth_middleware.py
│   │   │   ├── rate_limit_middleware.py
│   │   │   ├── logging_middleware.py
│   │   │   ├── audit_middleware.py
│   │   │   └── branch_isolation.py
│   │   └── v1/
│   │       ├── router.py               # Aggregates all v1 routers
│   │       ├── auth/
│   │       │   ├── router.py
│   │       │   └── schemas.py
│   │       ├── branches/
│   │       │   ├── router.py
│   │       │   └── schemas.py
│   │       ├── youths/
│   │       │   ├── router.py
│   │       │   └── schemas.py
│   │       ├── departments/
│   │       │   ├── router.py
│   │       │   └── schemas.py
│   │       ├── attendance/
│   │       │   ├── router.py
│   │       │   └── schemas.py
│   │       ├── events/
│   │       │   ├── router.py
│   │       │   └── schemas.py
│   │       ├── finance/
│   │       │   ├── router.py
│   │       │   └── schemas.py
│   │       ├── notifications/
│   │       │   ├── router.py
│   │       │   └── schemas.py
│   │       ├── analytics/
│   │       │   ├── router.py
│   │       │   └── schemas.py
│   │       ├── ai/
│   │       │   ├── router.py
│   │       │   └── schemas.py
│   │       └── users/
│   │           ├── router.py
│   │           └── schemas.py
│   │
│   ├── domain/
│   │   ├── entities/
│   │   │   ├── user.py
│   │   │   ├── branch.py
│   │   │   ├── youth.py
│   │   │   ├── department.py
│   │   │   ├── attendance.py
│   │   │   ├── event.py
│   │   │   └── pledge.py
│   │   ├── value_objects/
│   │   │   ├── email.py
│   │   │   ├── phone_number.py
│   │   │   └── role.py
│   │   ├── repositories/              # Abstract interfaces
│   │   │   ├── i_user_repository.py
│   │   │   ├── i_branch_repository.py
│   │   │   ├── i_youth_repository.py
│   │   │   ├── i_department_repository.py
│   │   │   ├── i_attendance_repository.py
│   │   │   ├── i_event_repository.py
│   │   │   └── i_pledge_repository.py
│   │   ├── events/                    # Domain events
│   │   │   ├── event_bus.py
│   │   │   └── domain_events.py
│   │   └── exceptions.py
│   │
│   ├── application/
│   │   ├── auth/
│   │   │   ├── service.py
│   │   │   └── dto.py
│   │   ├── branches/
│   │   │   ├── service.py
│   │   │   └── dto.py
│   │   ├── youths/
│   │   │   ├── service.py
│   │   │   └── dto.py
│   │   ├── departments/
│   │   │   ├── service.py
│   │   │   └── dto.py
│   │   ├── attendance/
│   │   │   ├── service.py
│   │   │   └── dto.py
│   │   ├── events/
│   │   │   ├── service.py
│   │   │   └── dto.py
│   │   ├── finance/
│   │   │   ├── service.py
│   │   │   └── dto.py
│   │   ├── notifications/
│   │   │   ├── service.py
│   │   │   └── dto.py
│   │   ├── analytics/
│   │   │   ├── service.py
│   │   │   └── dto.py
│   │   └── ai/
│   │       ├── service.py
│   │       └── dto.py
│   │
│   ├── infrastructure/
│   │   ├── database/
│   │   │   ├── models/                # SQLAlchemy ORM models
│   │   │   │   ├── base.py
│   │   │   │   ├── user.py
│   │   │   │   ├── branch.py
│   │   │   │   ├── youth.py
│   │   │   │   ├── department.py
│   │   │   │   ├── attendance.py
│   │   │   │   ├── event.py
│   │   │   │   └── pledge.py
│   │   │   └── repositories/          # Concrete SQLAlchemy implementations
│   │   │       ├── user_repository.py
│   │   │       ├── branch_repository.py
│   │   │       ├── youth_repository.py
│   │   │       ├── department_repository.py
│   │   │       ├── attendance_repository.py
│   │   │       ├── event_repository.py
│   │   │       └── pledge_repository.py
│   │   ├── external/
│   │   │   ├── email_service.py       # Resend adapter
│   │   │   ├── whatsapp_service.py    # Twilio adapter
│   │   │   ├── ai_service.py          # OpenAI + Gemini adapter
│   │   │   ├── storage_service.py     # Cloudinary adapter
│   │   │   └── push_service.py        # FCM adapter
│   │   └── security/
│   │       ├── jwt_handler.py
│   │       └── password_hasher.py
│   │
│   └── tasks/                         # Celery background tasks
│       ├── celery_app.py
│       ├── analytics.py
│       ├── notifications.py
│       ├── events.py
│       └── ai_processing.py
│
├── alembic/
│   ├── env.py
│   ├── versions/
│   └── alembic.ini
│
├── prisma/
│   ├── schema.prisma
│   ├── migrations/
│   └── seed.ts
│
├── tests/
│   ├── conftest.py
│   ├── unit/
│   │   ├── test_auth_service.py
│   │   ├── test_youth_service.py
│   │   └── test_attendance_service.py
│   ├── integration/
│   │   ├── test_auth_api.py
│   │   ├── test_youths_api.py
│   │   └── test_attendance_api.py
│   └── factories/
│       ├── user_factory.py
│       └── youth_factory.py
│
├── requirements.txt
├── requirements-dev.txt
├── .env
├── .env.example
├── Dockerfile
├── docker-compose.yml
└── Makefile
```

---

## 2. App Factory (`main.py`)

```python
# app/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from contextlib import asynccontextmanager

from app.core.config import settings
from app.core.database import create_tables
from app.api.v1.router import api_v1_router
from app.api.middleware.rate_limit_middleware import RateLimitMiddleware
from app.api.middleware.logging_middleware import LoggingMiddleware
from app.api.middleware.audit_middleware import AuditMiddleware

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    await create_tables()
    yield
    # Shutdown: cleanup connections

def create_app() -> FastAPI:
    app = FastAPI(
        title="Abundance Zone Youth Platform API",
        description="Production-grade youth management system for the Abundance Zone Region",
        version="1.0.0",
        docs_url="/docs" if settings.ENVIRONMENT != "production" else None,
        redoc_url="/redoc" if settings.ENVIRONMENT != "production" else None,
        lifespan=lifespan,
    )

    # ── Security Middleware ──────────────────────────────────────
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.ALLOWED_HOSTS)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(LoggingMiddleware)
    app.add_middleware(AuditMiddleware)

    # ── Routes ──────────────────────────────────────────────────
    app.include_router(api_v1_router, prefix="/api/v1")

    @app.get("/health", tags=["Health"])
    async def health_check():
        return {"status": "healthy", "version": "1.0.0"}

    return app

app = create_app()
```

---

## 3. Configuration (`core/config.py`)

```python
# app/core/config.py
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Literal

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # App
    APP_NAME: str = "Abundance Zone Youth Platform"
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    DEBUG: bool = False
    ALLOWED_HOSTS: list[str] = ["*"]
    CORS_ORIGINS: list[str] = ["http://localhost:3000"]

    # Database
    DATABASE_URL: str
    DATABASE_POOL_SIZE: int = 10
    DATABASE_MAX_OVERFLOW: int = 20

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # JWT
    JWT_SECRET_KEY: str
    JWT_REFRESH_SECRET_KEY: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Email
    RESEND_API_KEY: str
    FROM_EMAIL: str = "noreply@abundancezone.org"

    # WhatsApp / Twilio
    TWILIO_ACCOUNT_SID: str
    TWILIO_AUTH_TOKEN: str
    TWILIO_WHATSAPP_FROM: str = "whatsapp:+14155238886"

    # Storage
    CLOUDINARY_CLOUD_NAME: str
    CLOUDINARY_API_KEY: str
    CLOUDINARY_API_SECRET: str

    # AI
    OPENAI_API_KEY: str
    GOOGLE_AI_API_KEY: str

    # Rate Limiting
    RATE_LIMIT_PER_MINUTE: int = 60
    AUTH_RATE_LIMIT_PER_MINUTE: int = 10

    # Firebase
    FIREBASE_CREDENTIALS_PATH: str = "firebase-credentials.json"

settings = Settings()
```

---

## 4. Database Setup (`core/database.py`)

```python
# app/core/database.py
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from app.core.config import settings

engine = create_async_engine(
    settings.DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://"),
    pool_size=settings.DATABASE_POOL_SIZE,
    max_overflow=settings.DATABASE_MAX_OVERFLOW,
    pool_pre_ping=True,
    echo=settings.DEBUG,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

class Base(DeclarativeBase):
    pass

async def get_db() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
```

---

## 5. Application Service Pattern

```python
# app/application/youths/service.py
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import Depends

from app.infrastructure.database.repositories.youth_repository import YouthRepository
from app.infrastructure.external.storage_service import StorageService
from app.domain.events.event_bus import event_bus
from app.domain.events.domain_events import YouthRegistered
from app.core.database import get_db
from .dto import YouthCreateDTO, YouthUpdateDTO, YouthResponseDTO

class YouthService:
    def __init__(
        self,
        youth_repo: YouthRepository = Depends(),
        storage_service: StorageService = Depends(),
        db: AsyncSession = Depends(get_db),
    ):
        self.youth_repo = youth_repo
        self.storage_service = storage_service
        self.db = db

    async def create_youth(self, dto: YouthCreateDTO, created_by: str) -> YouthResponseDTO:
        # 1. Validate business rules
        existing = await self.youth_repo.get_by_phone(dto.phone, self.db)
        if existing and existing.branch_id == dto.branch_id:
            raise DuplicateYouthException(f"Youth with phone {dto.phone} already exists in this branch.")

        # 2. Create entity
        youth = await self.youth_repo.create(dto, self.db)

        # 3. Publish domain event (triggers notifications)
        await event_bus.publish(YouthRegistered(
            youth_id=youth.id,
            branch_id=youth.branch_id,
            name=youth.fullname,
        ))

        return YouthResponseDTO.model_validate(youth)

    async def list_youths(
        self,
        branch_id: str | None,
        department_id: str | None,
        search: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[YouthResponseDTO], int]:
        youths, total = await self.youth_repo.list_paginated(
            branch_id=branch_id,
            department_id=department_id,
            search=search,
            offset=(page - 1) * page_size,
            limit=page_size,
            db=self.db,
        )
        return [YouthResponseDTO.model_validate(y) for y in youths], total
```

---

## 6. Repository Pattern

```python
# app/infrastructure/database/repositories/youth_repository.py
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_
from sqlalchemy.orm import selectinload

from app.infrastructure.database.models.youth import YouthModel
from app.domain.repositories.i_youth_repository import IYouthRepository

class YouthRepository(IYouthRepository):

    async def get_by_id(self, youth_id: str, db: AsyncSession) -> YouthModel | None:
        result = await db.execute(
            select(YouthModel)
            .options(selectinload(YouthModel.department), selectinload(YouthModel.branch))
            .where(YouthModel.id == youth_id)
        )
        return result.scalar_one_or_none()

    async def list_paginated(
        self,
        branch_id: str | None,
        department_id: str | None,
        search: str | None,
        offset: int,
        limit: int,
        db: AsyncSession,
    ) -> tuple[list[YouthModel], int]:
        query = select(YouthModel)

        if branch_id:
            query = query.where(YouthModel.branch_id == branch_id)
        if department_id:
            query = query.where(YouthModel.department_id == department_id)
        if search:
            # Uses pg_trgm index for fuzzy search
            query = query.where(
                or_(
                    YouthModel.fullname.ilike(f"%{search}%"),
                    YouthModel.phone.ilike(f"%{search}%"),
                )
            )

        # Get total count
        count_result = await db.execute(select(func.count()).select_from(query.subquery()))
        total = count_result.scalar()

        # Get paginated results
        result = await db.execute(query.offset(offset).limit(limit))
        return result.scalars().all(), total

    async def create(self, dto, db: AsyncSession) -> YouthModel:
        youth = YouthModel(**dto.model_dump(exclude_none=True))
        db.add(youth)
        await db.flush()
        await db.refresh(youth)
        return youth
```

---

## 7. Rate Limiting Middleware

```python
# app/api/middleware/rate_limit_middleware.py
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
import time
from app.core.redis import redis_client
from app.core.config import settings

class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        # Identify client: prefer user ID from JWT, fallback to IP
        client_id = self._get_client_id(request)
        endpoint = request.url.path

        # Stricter limits for auth endpoints
        limit = (
            settings.AUTH_RATE_LIMIT_PER_MINUTE
            if "/auth/" in endpoint
            else settings.RATE_LIMIT_PER_MINUTE
        )

        key = f"rate_limit:{client_id}:{endpoint}"
        current = await redis_client.incr(key)
        if current == 1:
            await redis_client.expire(key, 60)

        if current > limit:
            return Response(
                content='{"error": {"code": "RATE_LIMIT_EXCEEDED", "message": "Too many requests."}}',
                status_code=429,
                headers={"Content-Type": "application/json", "Retry-After": "60"},
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(max(0, limit - current))
        return response

    def _get_client_id(self, request: Request) -> str:
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            return f"token:{auth[7:20]}"  # Use first 13 chars of token as ID
        return f"ip:{request.client.host}"
```

---

## 8. Celery Background Tasks

```python
# app/tasks/celery_app.py
from celery import Celery
from celery.schedules import crontab
from app.core.config import settings

celery_app = Celery(
    "abundance_zone",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=[
        "app.tasks.analytics",
        "app.tasks.notifications",
        "app.tasks.events",
        "app.tasks.ai_processing",
    ]
)

celery_app.conf.beat_schedule = {
    # Generate next 4 weeks of recurring events — every Sunday midnight
    "generate-recurring-events": {
        "task": "app.tasks.events.generate_recurring_events",
        "schedule": crontab(hour=0, minute=0, day_of_week=0),
    },
    # Refresh analytics cache — every 30 days
    "refresh-analytics-cache": {
        "task": "app.tasks.analytics.refresh_all_analytics",
        "schedule": crontab(hour=1, minute=0, day_of_month=1),
    },
    # Send weekly attendance summaries — every Monday 8am
    "weekly-attendance-summary": {
        "task": "app.tasks.notifications.send_weekly_attendance_summary",
        "schedule": crontab(hour=8, minute=0, day_of_week=1),
    },
}
```

---

## 9. Environment Variables (Backend)

```bash
# .env
# Application
APP_NAME="Abundance Zone Youth Platform"
ENVIRONMENT=development
DEBUG=true
ALLOWED_HOSTS=["localhost", "api.abundancezone.org"]
CORS_ORIGINS=["http://localhost:3000", "https://app.abundancezone.org"]

# Database
DATABASE_URL=postgresql://user:password@db.supabase.co:5432/postgres
DATABASE_POOL_SIZE=10
DATABASE_MAX_OVERFLOW=20

# Redis
REDIS_URL=redis://localhost:6379/0

# JWT (generate with: openssl rand -hex 32)
JWT_SECRET_KEY=your-256-bit-secret-key-here
JWT_REFRESH_SECRET_KEY=your-separate-256-bit-refresh-secret
ACCESS_TOKEN_EXPIRE_MINUTES=15
REFRESH_TOKEN_EXPIRE_DAYS=7

# Email (Resend)
RESEND_API_KEY=re_xxxxxxxxxxxx
FROM_EMAIL=noreply@abundancezone.org

# WhatsApp (Twilio)
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=xxxxxxxxxxxx
TWILIO_WHATSAPP_FROM=whatsapp:+14155238886

# Storage (Cloudinary)
CLOUDINARY_CLOUD_NAME=abundancezone
CLOUDINARY_API_KEY=xxxxxxxxxxxx
CLOUDINARY_API_SECRET=xxxxxxxxxxxx

# AI
OPENAI_API_KEY=sk-proj-xxxxxxxxxxxx
GOOGLE_AI_API_KEY=AIzaxxxxxxxxxxxx

# Rate Limiting
RATE_LIMIT_PER_MINUTE=60
AUTH_RATE_LIMIT_PER_MINUTE=10
```

---

## 10. Makefile (Developer Commands)

```makefile
# Makefile

.PHONY: dev test migrate seed lint format

dev:
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

test:
	pytest tests/ -v --cov=app --cov-report=html

migrate:
	alembic upgrade head

migrate-create:
	alembic revision --autogenerate -m "$(name)"

seed:
	python -m app.scripts.seed

lint:
	ruff check app/
	mypy app/

format:
	ruff format app/
	isort app/

celery-worker:
	celery -A app.tasks.celery_app worker --loglevel=info

celery-beat:
	celery -A app.tasks.celery_app beat --loglevel=info

docker-up:
	docker-compose up -d

docker-down:
	docker-compose down
```
