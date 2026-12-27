# Phase 01 — System Architecture

> **Abundance Zone Youth Management Platform**
> Architecture Pattern: Clean Architecture + DDD + Modular Monolith

---

## 1. Architecture Decision Record (ADR)

### ADR-001: Modular Monolith over Microservices

**Status:** Accepted

**Context:**
The platform serves a regional church youth network with predictable growth patterns. Microservices add operational overhead disproportionate to the current scale.

**Decision:**
Start with a **Modular Monolith** architecture that can be decomposed into microservices later if needed.

**Consequences:**
- Faster development velocity
- Single deployment unit (simpler DevOps)
- Modules remain independently evolvable
- Can extract services as domains grow independently

---

### ADR-002: Clean Architecture with DDD

**Status:** Accepted

**Context:**
The platform has clearly defined business domains: Branch, Youth, Department, Attendance, Finance, Events, Notifications.

**Decision:**
Apply **Clean Architecture** (Dependency Rule: dependencies point inward) combined with **Domain-Driven Design** tactical patterns (Entities, Value Objects, Repositories, Services).

---

## 2. System Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                        CLIENT LAYER                                  │
│                                                                     │
│   ┌───────────────────────────────────────────────────────────┐    │
│   │                 Next.js 15 (TypeScript)                    │    │
│   │   ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐   │    │
│   │   │  Pages   │ │Components│ │  State   │ │   API    │   │    │
│   │   │  (App    │ │(ShadCN + │ │(Zustand +│ │ Client   │   │    │
│   │   │  Router) │ │ Tailwind)│ │  Query)  │ │(Axios)   │   │    │
│   │   └──────────┘ └──────────┘ └──────────┘ └──────────┘   │    │
│   └───────────────────────────────────────────────────────────┘    │
│                              │ HTTPS/REST                           │
└─────────────────────────────────────────────────────────────────────┘
                               ↓
┌─────────────────────────────────────────────────────────────────────┐
│                      API GATEWAY LAYER                               │
│                                                                     │
│   ┌───────────────────────────────────────────────────────────┐    │
│   │              FastAPI Application Server                    │    │
│   │   ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐   │    │
│   │   │  CORS    │ │Rate      │ │JWT Auth  │ │  RBAC    │   │    │
│   │   │Middleware│ │Limiting  │ │Middleware│ │Middleware│   │    │
│   │   └──────────┘ └──────────┘ └──────────┘ └──────────┘   │    │
│   └───────────────────────────────────────────────────────────┘    │
│                              │                                      │
└─────────────────────────────────────────────────────────────────────┘
                               ↓
┌─────────────────────────────────────────────────────────────────────┐
│                    APPLICATION LAYER (Use Cases)                     │
│                                                                     │
│   ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐            │
│   │  Auth    │ │ Branch   │ │  Youth   │ │  Dept    │  ...        │
│   │  Service │ │  Service │ │  Service │ │  Service │            │
│   └──────────┘ └──────────┘ └──────────┘ └──────────┘            │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
                               ↓
┌─────────────────────────────────────────────────────────────────────┐
│                      DOMAIN LAYER (Core)                             │
│                                                                     │
│   ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐            │
│   │ Entities │ │  Value   │ │ Domain   │ │  Domain  │            │
│   │          │ │ Objects  │ │  Events  │ │  Rules   │            │
│   └──────────┘ └──────────┘ └──────────┘ └──────────┘            │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
                               ↓
┌─────────────────────────────────────────────────────────────────────┐
│                   INFRASTRUCTURE LAYER                               │
│                                                                     │
│   ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐            │
│   │Repository│ │PostgreSQL│ │  Redis   │ │External  │            │
│   │  (ORM)   │ │/Prisma   │ │  Cache   │ │  APIs    │            │
│   └──────────┘ └──────────┘ └──────────┘ └──────────┘            │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 3. Clean Architecture Layers

### Layer 1: Domain (Core Business Logic)
**No external dependencies.** Pure Python classes.

```
domain/
├── entities/
│   ├── user.py
│   ├── branch.py
│   ├── youth.py
│   ├── department.py
│   ├── attendance.py
│   ├── event.py
│   └── pledge.py
├── value_objects/
│   ├── email.py
│   ├── phone_number.py
│   ├── role.py
│   └── membership_status.py
├── repositories/          # Abstract interfaces only
│   ├── i_user_repository.py
│   ├── i_branch_repository.py
│   ├── i_youth_repository.py
│   └── ...
└── exceptions/
    ├── domain_exceptions.py
    └── validation_errors.py
```

### Layer 2: Application (Use Cases / Services)
**Depends on Domain only.**

```
application/
├── auth/
│   ├── commands/
│   │   ├── login_command.py
│   │   ├── register_command.py
│   │   └── reset_password_command.py
│   └── handlers/
│       ├── login_handler.py
│       └── register_handler.py
├── branches/
├── youths/
├── departments/
├── attendance/
├── events/
├── finance/
├── notifications/
└── analytics/
```

### Layer 3: Infrastructure (Adapters & Persistence)
**Depends on Application and Domain.**

```
infrastructure/
├── database/
│   ├── models/         # SQLAlchemy / Prisma-generated models
│   ├── repositories/   # Concrete implementations
│   └── migrations/
├── external/
│   ├── email_service.py      # Resend / SendGrid adapter
│   ├── whatsapp_service.py   # WhatsApp Business API
│   ├── ai_service.py         # OpenAI / Gemini adapter
│   └── storage_service.py    # Cloudinary / S3 adapter
└── security/
    ├── jwt_handler.py
    ├── password_hasher.py
    └── rbac_middleware.py
```

### Layer 4: Presentation (API Routes)
**Depends on Application layer only.**

```
api/
├── v1/
│   ├── auth/
│   ├── branches/
│   ├── youths/
│   ├── departments/
│   ├── attendance/
│   ├── events/
│   ├── finance/
│   ├── notifications/
│   └── analytics/
└── middleware/
    ├── auth_middleware.py
    ├── rate_limit_middleware.py
    └── logging_middleware.py
```

---

## 4. Domain-Driven Design Bounded Contexts

```
┌─────────────────────────────────────────────────────────────────┐
│                  BOUNDED CONTEXTS                                │
│                                                                 │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐      │
│  │   IDENTITY   │    │  MEMBERSHIP  │    │  MINISTRY    │      │
│  │   CONTEXT    │    │   CONTEXT    │    │   CONTEXT    │      │
│  │              │    │              │    │              │      │
│  │ - User       │    │ - Youth      │    │ - Event      │      │
│  │ - Role       │    │ - Branch     │    │ - Attendance │      │
│  │ - Session    │    │ - Department │    │ - Schedule   │      │
│  │ - Permission │    │ - Member     │    │ - RSVP       │      │
│  └──────────────┘    └──────────────┘    └──────────────┘      │
│                                                                 │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐      │
│  │  FINANCIAL   │    │COMMUNICATION │    │  ANALYTICS   │      │
│  │   CONTEXT    │    │   CONTEXT    │    │   CONTEXT    │      │
│  │              │    │              │    │              │      │
│  │ - Pledge     │    │ - Notification│   │ - Report     │      │
│  │ - Receipt    │    │ - Announcement│   │ - Insight    │      │
│  │ - Budget     │    │ - Reminder   │    │ - Prediction │      │
│  │ - Project    │    │ - Broadcast  │    │ - Leaderboard│      │
│  └──────────────┘    └──────────────┘    └──────────────┘      │
└─────────────────────────────────────────────────────────────────┘
```

### Context Communication
- **Identity → Membership**: User identity shared via User ID reference (anti-corruption layer)
- **Membership → Ministry**: Branch/Youth IDs referenced for attendance
- **Ministry → Analytics**: Events and attendance data aggregated for insights
- **Financial → Analytics**: Pledge data aggregated for financial leaderboards
- **Communication**: Consumes events from all contexts via internal event bus

---

## 5. Data Flow Architecture

### Request Flow (Read Operation)
```
Browser → Next.js Page → TanStack Query → Axios HTTP Client
  → FastAPI Router → RBAC Middleware → Application Service
  → Repository Interface → PostgreSQL (via Prisma/SQLAlchemy)
  → DTO → JSON Response → TanStack Query Cache → React Component
```

### Request Flow (Write Operation)
```
User Action → React Component → Zustand Action → TanStack Mutation
  → Axios POST/PUT/PATCH → FastAPI Router → Request Validator
  → Auth Middleware → RBAC Check → Use Case Handler
  → Domain Entity Validation → Repository → PostgreSQL Transaction
  → Audit Log → Domain Event → Notification Trigger (async)
  → Response DTO → Cache Invalidation → UI Update
```

### AI Request Flow
```
User AI Query → AI Floating Button Component → Axios POST /api/v1/ai/query
  → FastAPI AI Router → Auth Check → Context Builder
  → (Collect: user role, branch data, relevant stats)
  → LLM API Call (OpenAI/Gemini) with system prompt + context
  → Response Parser → Structured JSON → Frontend AI Panel
```

---

## 6. Multi-Tenancy Architecture

### Tenant Isolation Strategy: **Branch-Level Row Security**

```sql
-- Every data table includes branch_id for tenant isolation
-- PostgreSQL Row Level Security (RLS) policies enforce isolation

-- Example Policy
CREATE POLICY branch_isolation ON youths
  USING (branch_id = current_setting('app.current_branch_id')::uuid
         OR current_setting('app.user_role') = 'SUPER_ADMIN');
```

### Tenancy Model
```
Region (Single) ──── Super Admin scope
    │
    ├── Branch A (Tenant 1) ──── Coordinator A scope
    │       ├── Dept A1
    │       └── Dept A2
    │
    ├── Branch B (Tenant 2) ──── Coordinator B scope
    │       ├── Dept B1
    │       └── Dept B2
    │
    └── Branch N (Tenant N) ──── Coordinator N scope
```

---

## 7. Event-Driven Architecture (Internal)

For operations that span multiple bounded contexts, the platform uses an **internal event bus** (Python in-memory event dispatcher initially, upgradeable to Celery + Redis for background tasks).

### Domain Events

| Event                       | Producer           | Consumer(s)                         |
|-----------------------------|--------------------|-------------------------------------|
| `YouthRegistered`           | Youth Module       | Notification Module, Analytics      |
| `AttendanceRecorded`        | Attendance Module  | Analytics Module                    |
| `PledgeSubmitted`           | Finance Module     | Notification Module, Analytics      |
| `EventCreated`              | Event Module       | Notification Module                 |
| `ReceiptUploaded`           | Finance Module     | AI Service (async parse)            |
| `BroadcastCreated`          | Auth/Admin Module  | Notification Module                 |

```python
# Internal event bus pattern
class DomainEvent:
    pass

class YouthRegistered(DomainEvent):
    youth_id: str
    branch_id: str
    name: str
    timestamp: datetime

# Publisher
event_bus.publish(YouthRegistered(youth_id=..., branch_id=..., ...))

# Subscriber
@event_bus.subscribe(YouthRegistered)
async def send_welcome_notification(event: YouthRegistered):
    await notification_service.send_welcome(event.youth_id)
```

---

## 8. Caching Strategy

| Data Type                  | Cache Layer    | TTL        | Invalidation Trigger          |
|----------------------------|----------------|------------|-------------------------------|
| User session               | JWT (stateless)| 15 min (access) | Logout / token refresh   |
| Branch list                | TanStack Query | 5 min      | Branch create/update          |
| Youth list (paginated)     | TanStack Query | 2 min      | Youth add/edit/delete         |
| Analytics dashboard data   | Redis (server) | 30 min     | Manual refresh / cron job     |
| AI response cache          | Redis (server) | 1 hour     | Context change                |
| Attendance records         | TanStack Query | 1 min      | New attendance submission     |

---

## 9. Error Handling Architecture

### Error Categories & HTTP Codes

| Category              | HTTP Code | Example                              |
|-----------------------|-----------|--------------------------------------|
| Validation Error      | 422       | Missing required field               |
| Authentication Error  | 401       | Invalid / expired JWT                |
| Authorization Error   | 403       | Insufficient role permissions        |
| Not Found             | 404       | Youth or Branch not found            |
| Conflict              | 409       | Duplicate email registration         |
| Rate Limit            | 429       | Too many requests                    |
| Server Error          | 500       | Unhandled exception (sanitized)      |

### Error Response Contract
```json
{
  "success": false,
  "error": {
    "code": "YOUTH_NOT_FOUND",
    "message": "No youth found with the provided ID.",
    "field": null,
    "timestamp": "2026-05-12T10:30:00Z"
  }
}
```

---

## 10. Scalability Path

### Phase 1 (Current): Modular Monolith
- Single FastAPI application
- All modules in one codebase
- Shared PostgreSQL database
- Suitable for: up to ~5,000 active users

### Phase 2 (Growth): Background Workers
- Add Celery + Redis for async tasks
- AI processing offloaded to background workers
- Email/WhatsApp dispatch via task queues
- Suitable for: up to ~20,000 active users

### Phase 3 (Scale): Service Extraction
- Extract AI/ML service as separate microservice
- Extract Notification service
- Add API Gateway (Kong / Nginx)
- Suitable for: 20,000+ active users

### Phase 4 (Enterprise): Full Platform
- Event streaming (Kafka)
- Dedicated analytics pipeline
- CDN for media assets
- Multi-region deployment
