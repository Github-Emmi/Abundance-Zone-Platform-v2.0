# Phase 14 — Agent Master Prompt & Build Guide

> **Abundance Zone Youth Management Platform**
> This document provides the complete master prompt and module-by-module build instructions
> for AI coding agents to implement the platform from scratch.

---

## 1. Master Build Context

When starting a new implementation session, paste this block at the top of every agent conversation:

---

```
═══════════════════════════════════════════════════════════════════
  ABUNDANCE ZONE YOUTH MANAGEMENT PLATFORM — AGENT BUILD CONTEXT
═══════════════════════════════════════════════════════════════════

SYSTEM:
You are a senior full-stack software architect implementing the
Abundance Zone Youth Management Platform — a multi-tenant church
youth administration system for the Abundance Zone Region.

DOCUMENTATION ROOT: /docs/ (read ALL phase files before coding)
WORKSPACE ROOT: /Volumes/EmmiDev256G/Projects/Abundance-Zone-Platform/

TECHNOLOGY STACK:
- Frontend: Next.js 15 (App Router), TypeScript strict, Tailwind CSS v4, ShadCN UI
  Zustand v5, TanStack Query v5, Axios, Zod + React Hook Form, Recharts
- Backend: FastAPI 0.115.x, Python 3.12+, SQLAlchemy 2.0 async, Pydantic v2,
  Alembic, Celery + Redis
- Database: PostgreSQL 16 on Supabase, Prisma schema/migrations, SQLAlchemy runtime
- Auth: JWT HS256 (access 15min, refresh 7d httpOnly cookie), bcrypt 12 rounds
- AI: OpenAI GPT-4o-mini (chat), GPT-4o (vision/receipts), Gemini Flash (analytics)
- Notifications: Resend (email), Twilio WhatsApp, Firebase FCM, Supabase Realtime
- Storage: Cloudinary (images, receipts)
- Deploy: Vercel (frontend) + Render (backend) + Supabase (database)

ARCHITECTURE PATTERN: Clean Architecture + DDD + Modular Monolith

ROLES: SUPER_ADMIN | BRANCH_COORDINATOR | DEPARTMENT_LEADER | YOUTH_MEMBER

CRITICAL RULES:
1. Read the relevant docs/phase-NN-*.md before writing any module
2. Never store access tokens in localStorage — Zustand memory only
3. Refresh token must be httpOnly cookie only
4. All DB queries via SQLAlchemy ORM — no raw f-string SQL
5. All forms validated with Zod schemas before API submission
6. Every API route requires authentication except /auth/* and /health
7. Branch isolation: non-SA roles can only see their own branch data
8. Use the exact folder structure from phase-07 and phase-08 docs
9. Follow the design system from phase-13 (colors, typography, components)
10. Production-grade code only — no TODOs, no console.logs in production

CURRENT TASK: [DESCRIBE WHAT YOU ARE BUILDING IN THIS SESSION]
═══════════════════════════════════════════════════════════════════
```

---

## 2. Recommended Implementation Order

Build in this sequence to ensure dependencies are always satisfied:

```
Phase A — Foundation (Build First)
  ├── A1: Repository init + folder structure (both frontend & backend)
  ├── A2: Database schema (Prisma schema.prisma + first migration)
  ├── A3: Backend core (config, database, exceptions, JWT, password hasher)
  └── A4: Frontend core (layout, providers, auth store, Axios config)

Phase B — Authentication (Gate for Everything Else)
  ├── B1: Backend auth routes (register, login, logout, refresh, verify-email)
  ├── B2: Frontend auth pages (login, register, forgot-password, verify-email)
  └── B3: Route middleware (Next.js middleware.ts + FastAPI RBAC deps)

Phase C — Super Admin Modules
  ├── C1: Branch management (CRUD + stats)
  ├── C2: User management (create coordinators/admins)
  └── C3: Regional analytics dashboard

Phase D — Branch Coordinator Modules
  ├── D1: Youth member management (CRUD + profile + image upload)
  ├── D2: Department management (CRUD + members + schedules)
  ├── D3: Event management (CRUD + recurring events)
  └── D4: Attendance recording (bulk + individual + reports)

Phase E — Financial Module
  ├── E1: Pledge management (create + track)
  ├── E2: Payment recording (with AI receipt parsing)
  └── E3: Financial reports + leaderboard

Phase F — Communication & Notifications
  ├── F1: Announcement system (create + distribute)
  ├── F2: Notification preferences
  └── F3: Real-time notification feed (Supabase Realtime)

Phase G — AI Features
  ├── G1: AI chat assistant (role-aware)
  ├── G2: Bible verse + explanation (youth member)
  ├── G3: Analytics narrative (Gemini)
  └── G4: Sermon/teaching generator

Phase H — Youth Member Portal
  ├── H1: Personal dashboard (attendance, events, announcements)
  ├── H2: RSVP for events
  └── H3: AI companion (Bible, chat)

Phase I — Analytics & Reports
  ├── I1: Branch analytics dashboard (attendance heatmap, trends)
  ├── I2: Department leaderboard
  └── I3: AI-powered insights

Phase J — Production Prep
  ├── J1: Unit + integration tests (pytest + vitest)
  ├── J2: Docker + docker-compose
  └── J3: GitHub Actions CI/CD pipelines
```

---

## 3. Module-Specific Build Prompts

### Prompt A1 — Repository Scaffolding

```
Read docs/phase-07-frontend-architecture.md and docs/phase-08-backend-architecture.md.

Create the complete folder structure for both frontend/ and backend/ directories.
Do NOT write any implementation code yet — only create the folders and placeholder
__init__.py / index.ts files to establish the structure.

For frontend:
- Use Next.js 15 App Router with TypeScript
- Create all app/(auth)/, app/(dashboard)/, and app/(youth-portal)/ route groups
- Create all component subdirectories: ui/, layout/, shared/, charts/, features/

For backend:
- Create all domain/, application/, infrastructure/, api/v1/ subdirectories
- Create placeholder __init__.py files in every Python package
- Create requirements.txt with all packages from phase-02 docs

Verify the structure matches the docs exactly before finishing.
```

---

### Prompt A2 — Database Schema

```
Read docs/phase-03-database-schema.md.

Tasks:
1. Create prisma/schema.prisma with ALL models exactly as documented
2. Verify all relations, indexes, and enum types are present
3. Run: npx prisma migrate dev --name init
4. Verify migration SQL creates all tables
5. Create prisma/seed.ts with:
   - 1 Super Admin user (seeded email: superadmin@abundancezone.org)
   - 3 sample branches (Ikeja, Lekki, Abuja)
   - Default departments for each branch (from phase-06 docs)

Do NOT create SQLAlchemy models yet — that's a separate step.
```

---

### Prompt A3 — Backend Core Infrastructure

```
Read docs/phase-08-backend-architecture.md and docs/phase-05-auth-flow.md.

Implement backend core layer:

1. app/core/config.py — Pydantic Settings class with ALL env vars listed in docs
2. app/core/database.py — Async SQLAlchemy engine, session factory, get_db dependency
3. app/core/redis.py — Redis client using aioredis
4. app/core/exceptions.py — All custom exception classes:
   - AuthenticationError, ForbiddenError, NotFoundError, ConflictError,
     ValidationError, TooManyRequestsError

5. app/infrastructure/security/jwt_handler.py — JWTHandler class (full implementation)
6. app/infrastructure/security/password_hasher.py — PasswordHasher using bcrypt 12 rounds

7. app/infrastructure/database/models/base.py — SQLAlchemy Base with:
   - id (UUID, default uuid_generate_v4())
   - created_at (timestamp with timezone, default now())
   - updated_at (timestamp with timezone, auto-updated)

8. All SQLAlchemy model files matching the Prisma schema from phase-03

9. app/api/deps.py — FastAPI dependencies:
   - get_db (yields AsyncSession)
   - get_current_user (decodes JWT, returns User)
   - require_role(roles: list[str]) factory function

10. app/main.py — App factory with all middleware registered

Write complete implementation for every file, no placeholders.
```

---

### Prompt B1 — Authentication Backend

```
Read docs/phase-05-auth-flow.md completely.

Implement the full authentication module:

1. app/infrastructure/database/models/user.py — User, RefreshToken,
   EmailVerification, PasswordResetToken SQLAlchemy models

2. app/infrastructure/database/repositories/user_repository.py — All methods:
   - get_by_id, get_by_email, create, update, delete
   - create_refresh_token, get_refresh_token, delete_refresh_token
   - create_email_verification, get_email_verification, delete_email_verification

3. app/application/auth/service.py — AuthService with:
   - register() — creates user, sends verification email
   - login() — validates credentials, issues token pair, saves refresh token
   - logout() — deletes refresh token from DB
   - refresh() — validates refresh token, issues new access token (rotation)
   - verify_email() — marks email as verified
   - request_password_reset() — creates reset token, sends email
   - reset_password() — validates token, updates password hash

4. app/api/v1/auth/schemas.py — All Pydantic request/response schemas
5. app/api/v1/auth/router.py — All 10 auth routes from phase-04 docs

6. app/infrastructure/external/email_service.py — Resend email adapter:
   - send_verification_email() with HTML template from phase-05 docs
   - send_password_reset_email()
   - send_welcome_email()

Test: POST /api/v1/auth/register → verify email → POST /api/v1/auth/login
```

---

### Prompt D1 — Youth Management Module (Full Stack)

```
Read docs/phase-06-core-modules.md (Youth Module section) and
docs/phase-04-api-design.md (Youth routes section) and
docs/phase-13-ui-ux-guidelines.md.

Backend:
1. SQLAlchemy Youth model (app/infrastructure/database/models/youth.py)
2. YouthRepository — CRUD + paginated list with branch_id + search + department filters
3. YouthService — create, update, delete, list, get_by_id (with branch isolation)
4. API schemas (YouthCreateSchema, YouthUpdateSchema, YouthResponse)
5. Youths router — all 9 routes from phase-04 docs
6. StorageService — upload_profile_image() to Cloudinary with validation

Frontend:
1. app/(dashboard)/youths/page.tsx — DataTable with columns: Avatar+Name+Phone,
   Gender, Department, Status, Attendance%, Actions
2. app/(dashboard)/youths/[id]/page.tsx — Full youth profile page
3. app/(dashboard)/youths/new/page.tsx — Add youth form
4. components/features/youths/YouthForm.tsx — Zod-validated form with all fields
5. components/features/youths/YouthProfileCard.tsx — Profile sidebar card
6. hooks/useYouths.ts — TanStack Query hooks (useYouths, useYouth, useCreateYouth,
   useUpdateYouth, useDeleteYouth)

Ensure:
- Branch coordinators only see their branch's youths
- Super admins see all youths (with branch filter option)
- Image upload preview before submit
- Pagination, search, and department filter on the list page
```

---

### Prompt D4 — Attendance Recording Module

```
Read docs/phase-06-core-modules.md (Attendance System section) completely.

Backend:
1. EventModel + AttendanceModel + RSVPModel (SQLAlchemy)
2. AttendanceRepository:
   - bulk_record(event_id, records: list[{youth_id, status, notes}])
   - get_event_attendance(event_id) → list with youth details
   - get_youth_history(youth_id, limit=52) → weekly history for heatmap
   - get_branch_stats(branch_id, days=30) → summary stats
3. RecurringEventGenerator — auto-generates 4 weeks ahead for each event type
   (Sunday Service, Tuesday Night, Thursday Night, Friday Night, Saturday Revival)
4. AttendanceService — record_bulk, get_event_attendance, get_heatmap_data
5. All attendance API routes from phase-04 docs

Frontend:
1. app/(dashboard)/attendance/page.tsx — Event list with "Record Attendance" button
2. app/(dashboard)/attendance/[eventId]/record/page.tsx — Bulk attendance sheet:
   - List all youths in branch
   - Toggle Present / Late / Absent for each
   - "Mark All Present" quick action
   - Submit saves all records in one API call
3. components/features/attendance/AttendanceHeatmap.tsx — 12-week visual grid
   from phase-13 design specs (green=present, amber=late, gray=absent)
4. components/features/attendance/AttendanceStats.tsx — Rate % with trend
```

---

### Prompt E2 — Financial Module with AI Receipt Parsing

```
Read docs/phase-06-core-modules.md (Finance Module section) and
docs/phase-09-ai-ml-integration.md (Receipt Parsing section).

Backend:
1. Pledge + Payment SQLAlchemy models
2. FinanceRepository — CRUD for pledges + payments + leaderboard query
3. FinanceService:
   - create_pledge, record_payment, get_pledge_summary
   - get_financial_leaderboard(branch_id, limit=10)
4. AI receipt parsing: POST /api/v1/finance/parse-receipt
   - Accepts multipart/form-data with image file
   - Validates file type and size
   - Uploads to Cloudinary, gets secure_url
   - Passes to AIService.parse_receipt(image_url)
   - Returns extracted: amount, date, reference, bank, confidence
   - Frontend auto-fills payment form with parsed data (editable)
5. All finance API routes

Frontend:
1. Pledge list page with status badges (Pending/Partial/Fulfilled)
2. Payment recording modal:
   - Upload receipt image
   - AI auto-fill button (calls parse-receipt endpoint)
   - Parsed fields shown in form, user can edit
   - Manual entry fallback if AI confidence < 0.6
3. Financial leaderboard card with medal badges (🥇🥈🥉)
```

---

### Prompt G1 — AI Chat Assistant

```
Read docs/phase-09-ai-ml-integration.md completely.

Backend:
1. AIConversation + AIInsight SQLAlchemy models
2. AIService (app/application/ai/service.py) — full implementation:
   - chat() — role-aware, with conversation history, context injection
   - generate_daily_bible_verse() — GPT-4o-mini
   - explain_bible_passage() — GPT-4o-mini
   - generate_analytics_narrative() — Gemini Flash
   - generate_teaching() — GPT-4o-mini
3. AICache — Redis-backed caching for analytics/bible/teaching
4. All AI API routes from phase-04 docs

Frontend:
1. components/features/ai/AIFloatingButton.tsx — Fixed bottom-right button
   (only shown for authorized roles based on PERMISSIONS config)
2. components/features/ai/AIChatPanel.tsx — Slide-over panel:
   - Message history (scrollable)
   - User messages (right-aligned, gold bg)
   - AI messages (left-aligned, card bg)
   - Quick action chips: "Attendance Summary", "Top Departments", etc.
   - Auto-scroll to latest message
   - Typing indicator (3 dots animation) while waiting for response
3. For YOUTH_MEMBER role only:
   - app/(youth-portal)/bible/page.tsx — Daily verse card + passage lookup
   - Verse card with reference, text, explanation, challenge, prayer
```

---

## 4. Testing Checklist (Per Module)

For each completed module, verify:

```markdown
### Auth Module
- [ ] Register with valid data → email verification sent
- [ ] Login with unverified email → 403 with clear message
- [ ] Login with wrong password → 401, attempt counter incremented
- [ ] 5 failed logins → account locked for 15 minutes
- [ ] Refresh token rotation works (old token invalidated after use)
- [ ] Logout deletes refresh token from DB
- [ ] Password reset flow end-to-end

### Youth Module
- [ ] SUPER_ADMIN can see all branches' youths
- [ ] BRANCH_COORDINATOR can only see their branch
- [ ] Duplicate phone in same branch → 409 Conflict
- [ ] Profile image upload validates type + size
- [ ] Pagination returns correct total count
- [ ] Search by name works correctly

### Attendance Module
- [ ] Bulk record saves all records atomically
- [ ] Cannot record attendance for future events
- [ ] Heatmap data covers last 12 weeks
- [ ] Attendance rate calculation is correct

### Finance Module
- [ ] Payment amount cannot exceed pledge amount
- [ ] AI receipt parsing rejects non-image files
- [ ] Leaderboard only shows members of current branch

### AI Module
- [ ] Chat response respects role boundaries (BC cannot query other branches)
- [ ] Bible verse response has all required fields
- [ ] Analytics narrative uses Gemini (not OpenAI)
- [ ] Cached responses are returned for analytics (TTL 30 days)
```

---

## 5. Environment Setup Script

```bash
#!/bin/bash
# scripts/setup-dev.sh — Run once after cloning

echo "Setting up Abundance Zone Platform development environment..."

# Backend
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env
echo "✅ Backend dependencies installed"
echo "⚠️  Edit backend/.env with your local API keys before continuing"

# Frontend
cd ../frontend
npm install
cp .env.local.example .env.local
echo "✅ Frontend dependencies installed"
echo "⚠️  Edit frontend/.env.local with your local values"

# Start services with Docker
cd ..
docker-compose up -d postgres redis
echo "✅ PostgreSQL and Redis started"
sleep 5

# Run migrations
cd backend
npx prisma migrate dev --name init
npx prisma db seed
echo "✅ Database migrated and seeded"

echo ""
echo "🎉 Setup complete! Start development with:"
echo "   Terminal 1: cd backend && source .venv/bin/activate && make dev"
echo "   Terminal 2: cd frontend && npm run dev"
echo "   Backend API: http://localhost:8000/docs"
echo "   Frontend:    http://localhost:3000"
```

---

## 6. Documentation Index

| Phase | File | Description |
|-------|------|-------------|
| 00 | [phase-00-project-overview.md](phase-00-project-overview.md) | Project vision, roles, capability matrix, module overview |
| 01 | [phase-01-system-architecture.md](phase-01-system-architecture.md) | Architecture decisions, Clean Architecture layers, DDD contexts |
| 02 | [phase-02-tech-stack.md](phase-02-tech-stack.md) | Full tech stack with justifications, requirements.txt, package.json |
| 03 | [phase-03-database-schema.md](phase-03-database-schema.md) | Prisma schema, ERD, RLS policies, migrations |
| 04 | [phase-04-api-design.md](phase-04-api-design.md) | All REST API routes with request/response contracts |
| 05 | [phase-05-auth-flow.md](phase-05-auth-flow.md) | JWT flow, RBAC, auth implementation, frontend auth |
| 06 | [phase-06-core-modules.md](phase-06-core-modules.md) | Detailed spec for all 9 core modules |
| 07 | [phase-07-frontend-architecture.md](phase-07-frontend-architecture.md) | Next.js structure, components, state, form patterns |
| 08 | [phase-08-backend-architecture.md](phase-08-backend-architecture.md) | FastAPI structure, service/repo patterns, Celery |
| 09 | [phase-09-ai-ml-integration.md](phase-09-ai-ml-integration.md) | OpenAI, Gemini, LangChain, ML pipeline, cost strategy |
| 10 | [phase-10-security.md](phase-10-security.md) | OWASP mitigations, headers, file uploads, audit logging |
| 11 | [phase-11-deployment.md](phase-11-deployment.md) | Vercel, Render, Supabase setup, production checklist |
| 12 | [phase-12-cicd-docker.md](phase-12-cicd-docker.md) | GitHub Actions workflows, Docker, docker-compose |
| 13 | [phase-13-ui-ux-guidelines.md](phase-13-ui-ux-guidelines.md) | Design system, colors, typography, component patterns |
| 14 | [phase-14-agent-master-prompt.md](phase-14-agent-master-prompt.md) | This file — master prompts, build order, testing |
