# Abundance Zone Youth Management Platform

A role-aware youth ministry management platform for regional and branch operations. This directory contains the active Django implementation: a server-rendered modular monolith with ORM-backed dashboards, forms, HTMX interactions, and role-scoped workflows.

> **Implementation status:** This README describes the Django application in this directory, not every feature in the broader architecture proposals. The phase documents include an earlier Next.js/FastAPI/Prisma design. The active application now mounts a Django REST Framework API and a GraphQL query schema, but they use Django session authentication and do not implement the separate FastAPI JWT contract. The API coverage and remaining gaps are listed below. See [the Django source of truth](../docs/DJANGO_SOURCE_OF_TRUTH.md).

## Product Overview

The platform centralizes youth profiles and operational work across multiple branches. Super Administrators have regional visibility; Branch Coordinators are scoped to their branch; Department Leaders and Youth Members receive role-specific access.

The current Django application includes:

- Session-based sign-in, a custom user model, role-based dashboard routing, and server-side access checks.
- Branch and Department management, including branch-scoped coordinator workflows and Youth-based department leader assignment.
- Youth profile management, search/filtering, import/export, bulk archive, and lifecycle status handling.
- Event listing, calendar, creation and editing, RSVP, cancellation, and event attendance workflows.
- Attendance recording, bulk operations, CSV export, and attendance reporting.
- Pledge, payment, and transaction workflows.
- Super Admin analytics calculated from application records, including youth, attendance, event, revenue, branch, alert, and activity summaries, plus CSV export.
- An AI & Insights experience with persisted chat history, generated insight snapshots, youth attendance-risk analysis, department scoring, and youth-growth projection.
- Notifications, scheduled Celery tasks, Django Admin, and responsive server-rendered pages using HTMX and Tailwind CSS.

Feature presence does not imply production validation. Third-party AI calls require provider credentials; the AI service falls back to a local response when providers are not configured or unavailable. AI and risk outputs are decision support and should be reviewed by people.

## Roles

| Role | Intended scope |
| --- | --- |
| `SUPER_ADMIN` | Regional administration and analytics across branches. |
| `BRANCH_COORDINATOR` | Operational management for the coordinator's assigned branch. |
| `DEPARTMENT_LEADER` | Department-level tools and relevant member workflows. |
| `YOUTH_MEMBER` | Personal account and member-facing workflows. |

Authorization is enforced in Django views and querysets, not only by hiding interface controls. For Department management, Super Admins can manage departments across branches; Branch Coordinators can create and edit only in branches they coordinate. Youth's department relationship protects referenced records, so deactivation is used instead of unsafe hard deletion.

## Architecture

The active application is a Django modular monolith. Django models and migrations are the data contract; views/forms implement request validation and access control; Django templates render full pages and HTMX partial responses.

| Area | Implementation |
| --- | --- |
| Web application | Django 5.2, Python 3.13 target, Django templates, HTMX, Alpine.js, Tailwind CSS 3, DaisyUI, and P5.js assets. |
| Identity | Custom Django user model, Django session authentication, and application roles. `django-allauth` is installed, but do not infer that every Allauth flow is enabled from the dependency alone. |
| Persistence | Django ORM; SQLite by default for local development, PostgreSQL supported through `DATABASE_URL`. |
| Async and realtime foundations | Celery, Redis, Django Channels, and `channels-redis`; local `DEBUG` uses an in-memory Channels layer. |
| Analytics and AI | ORM aggregations, Pandas, NumPy, scikit-learn, Statsmodels, Joblib, LangChain integrations, OpenRouter, and Google Gemini. Provider access is optional and configured by environment variables. |
| Static files and serving | WhiteNoise, `collectstatic`, and Gunicorn in the Docker image. |
| API capabilities | Django REST Framework mounts role-scoped, session-authenticated resources at `/api/v1/`; Graphene-Django mounts read-only domain queries at `/graphql/`. |

### Application Map

```text
config/                  Django settings, root URLs, ASGI/WSGI, Celery, GraphQL schema
apps/accounts/           Custom user, sign-in, role routing, navigation, admin shell
apps/branches/           Branch domain and management workflows
apps/departments/        Department dashboard, forms, access rules, lifecycle
apps/youths/             Youth domain, profile and administration workflows
apps/events/             Event, RSVP, calendar, reminders, and attendance links
apps/attendance/         Attendance records and reporting
apps/finance/            Pledges, payments, and transactions
apps/notifications/      Notification domain and management
apps/analytics/          ORM-backed analytics dashboard and CSV export
apps/ai/                 AI services, risk analysis, chat, and insight snapshots
templates/               Shared layouts, dashboards, pages, and HTMX partials
static/                  Tailwind input, generated CSS, JavaScript, and vendor assets
tests/                   Cross-app and integration-oriented tests
```

### Useful Routes

| Route | Purpose |
| --- | --- |
| `/` | Sign-in page. |
| `/dashboard/` | Role-based dashboard redirect. |
| `/dashboard/super-admin/` | Super Admin home. |
| `/departments/` | Department dashboard. |
| `/youths/`, `/branches/`, `/events/` | Domain management pages. |
| `/attendance/`, `/finance/` | Attendance and finance workflows. |
| `/analytics/` | Super Admin analytics and reporting. |
| `/ai/` | Super Admin AI & Insights. |
| `/admin/` | Django Admin. |
| `/api/v1/` | Paginated, session-authenticated REST API. |
| `/graphql/` | GraphQL query endpoint; GraphiQL is enabled only when `DEBUG=true`. |

### REST API

The API uses Django REST Framework `SessionAuthentication`. Authenticate through the Django web session; there are no JWT token, registration, refresh, or password-reset API endpoints. Unsafe requests (POST/PUT/PATCH/DELETE) require a valid CSRF token. List endpoints use page-number pagination (50 items per page by default), and querysets enforce role/branch/department scope server-side.

| Endpoint | Methods and behavior |
| --- | --- |
| `/api/v1/auth/me/` | `GET` current user's role and branch/department context. |
| `/api/v1/branches/` | `GET` in-scope branches; Super Admin `POST`, `PUT`, `PATCH`, and soft-deactivate `DELETE`. Detail routes include `/stats/`, `/departments/`, and `/youths/`. |
| `/api/v1/departments/` | Scoped list and detail; Super Admin or assigned Branch Coordinator create/update. `members/`, `attendance/`, and `analytics/` detail routes are available; `DELETE` deactivates instead of removing records. |
| `/api/v1/youths/` | Scoped list/detail, with `search`, `status`, `branch`, and `department` filters; Super Admin/Branch Coordinator writes; archive, attendance, and risk-analysis detail routes. `DELETE` archives. |
| `/api/v1/events/` | Scoped list/detail, Super Admin/Branch Coordinator create/update, RSVP and RSVP-list detail routes. Coordinators can read but cannot mutate regional events; `DELETE` cancels an event to retain history. |
| `/api/v1/attendance/` | Scoped list/detail, bulk recording, summary, and heatmap routes. Write permission is limited to Super Admins, Branch Coordinators, and Department Leaders. Bulk input is validated and committed transactionally. |
| `/api/v1/pledges/`, `/api/v1/payments/`, `/api/v1/transactions/` | Role-scoped finance resources; transactions are restricted to Super Admins and Branch Coordinators. |
| `/api/v1/notifications/` | Authenticated user's notification list and detail only. |
| `/api/v1/analytics/summary/` | Regional dashboard metrics; Super Admin only. |

The mounted API is a useful Django resource API, not a complete implementation of every route in the older FastAPI design. In particular, JWT auth, department schedules, recurring-event generation endpoints, and several proposal-only finance/notification operations are not exposed here. DRF's browsable API can be used while signed in; the router root is `/api/v1/`.

### GraphQL

GraphQL is query-only; no mutations are exposed. `health` is public. Domain fields require an authenticated Django session, and `analyticsSummary` additionally requires the Super Admin role. Queries include `branches`, `branch(id:)`, `departments`, `youths`, `events`, `attendanceRecords`, and `analyticsSummary`. List fields accept relevant filters and a `limit` capped at 100. The schema applies the same role-scoped query helpers as REST.

Example query:

```graphql
query BranchOverview {
	branches(active: true, limit: 20) {
		id
		name
		code
		youthCount
		departmentCount
	}
}
```

## Local Development

### Prerequisites

- Python 3.13 (the Docker image and CI currently use Python 3.13).
- Node.js and npm for installing/building the Tailwind assets.
- Git. Redis is optional for the basic local web experience; it is required for Celery jobs and the non-debug Redis Channels configuration.
- PostgreSQL is optional locally. The default development database is SQLite.

Run commands from this directory, `abundance_zone_django_project/`.

### Setup

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements/development.txt
npm ci
cp .env.example .env
```

Replace `SECRET_KEY` in `.env` with a locally generated key. One way to generate it is:

```bash
python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())'
```

The example environment uses `DEBUG=true`, a local SQLite database, and the console email backend. Never use its placeholder secret or debug settings in a public deployment. `config/settings.py` reads `.env.local` and `.env`; environment variables supplied by the host can also configure settings.

Create the schema and an administrator, then build the CSS:

```bash
python manage.py migrate
python manage.py createsuperuser
npm run build:css
```

Start Django:

```bash
python manage.py runserver
```

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/). The login page is mounted at `/` in the current URL configuration. After sign-in, use the role-appropriate dashboard. A fresh database has no demo organization data; add records through the application workflows or Django Admin.

### Optional Background Services

Set `REDIS_URL` to a reachable Redis instance, then run these in separate terminals when exercising scheduled/background work:

```bash
celery -A config.celery worker -l info
celery -A config.celery beat -l info --scheduler django_celery_beat.schedulers:DatabaseScheduler
```

The development settings use an in-memory Channels layer. For non-debug settings, Channels uses Redis. Configure external AI providers only when needed:

```dotenv
OPENROUTER_API_KEY=
OPENROUTER_MODEL=openai/gpt-4o-mini
GOOGLE_AI_API_KEY=
GOOGLE_AI_MODEL=gemini-1.5-flash
```

Do not commit real credentials. If no provider is configured, the AI service uses its local fallback for supported prompts; that fallback is not a language model.

## Docker Development

The included development Compose file starts PostgreSQL, Redis, Django's development server, a Celery worker, and Celery Beat. It imports the host `.env` into each application service; Compose sets the internal database/Redis URLs for the container network. It is for local development and runs Django `runserver`.

```bash
docker compose up --build
```

In another terminal, apply migrations and create the initial administrator:

```bash
docker compose exec web python manage.py migrate
docker compose exec web python manage.py createsuperuser
```

Then open [http://127.0.0.1:8000/](http://127.0.0.1:8000/). Stop the services with `docker compose down`. The Postgres data is kept in the Compose volume unless that volume is explicitly removed.

The project Dockerfile builds a Gunicorn image and collects static assets. It binds to port `8000` and does not apply migrations automatically. Production deployments must arrange migrations, secrets, persistent media storage, service health monitoring, and any platform-specific port configuration.

### Production Compose

The production stack is in `docker-compose.production.yml`. It runs the non-root Gunicorn image, PostgreSQL, Redis with password authentication, Celery worker/beat, an explicit migration job, persistent database/media volumes, and health checks. PostgreSQL and Redis are not published to the host; the web port binds to localhost for a host-level TLS reverse proxy.

Prepare the environment file on the deployment host. Use strong, unique secrets and keep `.env` out of version control:

```bash
cp .env.production.example .env
# Edit .env: set SECRET_KEY, ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS,
# POSTGRES_PASSWORD, REDIS_PASSWORD, email configuration, and provider keys.
```

The Compose services load every variable in `.env`. Compose explicitly overrides `DEBUG`, database/Redis URLs, and the internal web port. Database passwords in the example are intended to be long URL-safe random values (hex is suitable because the database URL embeds the password).

```bash
docker compose -f docker-compose.production.yml build
docker compose -f docker-compose.production.yml up -d db redis
docker compose -f docker-compose.production.yml --profile tools run --rm migrate
docker compose -f docker-compose.production.yml up -d web celery beat
docker compose -f docker-compose.production.yml ps
```

Configure the host reverse proxy to serve HTTPS and forward `X-Forwarded-Proto: https` to the app at `127.0.0.1:${APP_PORT:-8000}`. HSTS subdomain inclusion/preload remain opt-in: enable them only after confirming every relevant subdomain is permanently HTTPS. Back up and test restoring the PostgreSQL and media volumes before accepting production data.

### Docker Verification

```bash
docker build --target test -t abundance-zone-platform:test .
docker run --rm abundance-zone-platform:test
docker run --rm abundance-zone-platform:test python manage.py test \
	apps.accounts.tests apps.ai.tests apps.analytics.tests apps.attendance.tests \
	apps.branches.tests apps.departments.tests apps.events.tests apps.finance.tests \
	apps.notifications.tests apps.youths.tests --verbosity 1
docker build --target production -t abundance-zone-platform:production .
```

The first test command runs pytest-style tests; the second runs app-local Django tests. The production target runs `collectstatic` at image build time. Migrations are an explicit deployment release step.

## Testing and Quality Checks

The repository's CI workflow is configured to run the following checks using PostgreSQL 16 and Python 3.13:

```bash
python manage.py makemigrations --check --dry-run
python manage.py migrate --noinput
python manage.py check
python manage.py test apps.accounts.tests apps.ai.tests apps.analytics.tests apps.attendance.tests \
	apps.branches.tests apps.departments.tests apps.events.tests apps.finance.tests \
	apps.notifications.tests apps.youths.tests --verbosity 1
pytest -q
ruff check apps/api config/schema.py config/settings.py config/urls.py tests/test_api.py tests/test_events.py
```

Pytest is configured for the project-level `test_*.py` and `*_tests.py` suite. App-local Django modules named `tests.py` are run explicitly with Django's test runner to avoid importing app models under a conflicting package name.

For fast iteration, run a focused test module. Django `TestCase` modules can be run with Django's test runner; pytest-style integration tests live under `tests/`:

```bash
python manage.py test apps.departments.tests
pytest -q tests/test_ai_integration.py
```

Measure coverage across both test groups with the development dependency `coverage`:

```bash
coverage run --parallel-mode --branch --source=apps,config manage.py test \
	apps.accounts.tests apps.ai.tests apps.analytics.tests apps.attendance.tests \
	apps.branches.tests apps.departments.tests apps.events.tests apps.finance.tests \
	apps.notifications.tests apps.youths.tests --verbosity 1
coverage run --parallel-mode --branch --source=apps,config -m pytest -q
coverage combine
coverage report -m
coverage html
```

Open `htmlcov/index.html` to inspect file-level coverage. Coverage should be measured from the current checkout; this README does not assert a percentage. For release readiness, set and enforce a reviewed threshold, and prioritize branch/role authorization, data-changing forms, lifecycle rules, and failure paths. The checked-in CI workflow currently does not enforce a coverage threshold.

The test suite includes authentication/role routing, dashboard behavior, AI integration behavior, events, youth management, the Super Admin shell, analytics export, and Department permissions/workflows. CI is a quality gate, not a substitute for production database, browser, accessibility, load, or security testing. The lint workflow covers the changed API/deployment slice; broader repository Ruff cleanup remains separate work.

### Current Validation Snapshot

Observed on 2026-12-27; rerun these checks after changes because this status can become outdated:

| Check | Result |
| --- | --- |
| `manage.py check` | Passed with no system-check issues. |
| `makemigrations --check --dry-run` | Passed; no migration changes detected. |
| Explicit app-local Django test modules | Passed: 45 tests across accounts, AI, analytics, attendance, branches, departments, events, finance, notifications, and youths. |
| RSVP capacity regression | Passed after correcting the fixture to create a Youth profile in the event branch and department. |
| `pytest -q tests/test_api.py` | 15 API and GraphQL tests pass as part of the full `tests/` run, including role scopes, CSRF, soft-delete behavior, regional-event permissions, and malformed bulk input. |
| `pytest -q` | Passed: 85 tests, including the API suite and corrected RSVP capacity regression. |
| Changed-file Ruff checks | Passed for the API/schema/settings/routes and touched API/RSVP tests. The repository-wide Ruff command still reports pre-existing findings outside this task. |

CI now runs the 45 app-local Django tests explicitly and then runs the 85-test pytest suite. The repository-wide Ruff command still reports pre-existing findings outside this task, so the complete workflow is not yet green until those lint findings are addressed.

## Delivery Phases and Acceptance Criteria

The phase documents describe the intended product and step-by-step delivery sequence. Treat the criteria below as acceptance gates to verify for each release; they are not claims that every target has already been achieved.

| Phase | Deliverables | Measurable exit criteria |
| --- | --- | --- |
| Foundation and identity | Django configuration, custom user, roles, domain models, migrations, sign-in and role routing. | `manage.py check` passes; migration drift check reports no changes; tests prove authenticated and unauthenticated access and role boundaries. |
| Management workflows | Branch, Youth, Department, Event, attendance, finance, and notification operations. | CRUD/lifecycle tests cover valid and invalid input; users cannot read or mutate records outside their authorized scope; all state changes use validated POST flows and CSRF protection. |
| Super Admin analytics | Regional KPIs, trends, alerts, activity, filters/partials, branch comparison, and CSV export. | Dashboard values reconcile with seeded database fixtures; CSV headers and rows match source records; empty states and invalid filter values are tested. |
| AI and data science | AI provider integration/fallback, saved conversations and insight snapshots, growth projection, department scoring, attendance-risk indicators. | Provider-offline behavior is tested; model/heuristic inputs and outputs are documented; generated narratives are labeled and reviewed; forecasts are evaluated on held-out historical data before operational use. |
| Async and notifications | Celery worker/beat, Redis-backed Channels outside debug, notification delivery. | Tasks are idempotent and observable; retries/failures are tested; scheduled work is demonstrated in a deployment-like environment. |
| Production hardening | Deployment configuration, database/media strategy, backups, monitoring, accessibility, performance and security review. | Django deployment checks pass with production settings; TLS and secure cookies are verified; backups are restore-tested; page-load target is under 2 seconds, uptime target is 99.9%, AI response target is under 5 seconds, and a 500-user concurrency target is load-tested before those targets are advertised. |

The source architecture documents also list an API p95 target below 300 ms. The Django API is now mounted, but that target has not been load-tested. The older documented endpoint contract is only partially implemented; see the API scope above. Production performance, uptime, concurrency, and security certification are not established by container smoke tests.

## Production Readiness Notes

The Dockerfile provides a Gunicorn entry point, PostgreSQL and Redis integrations are configurable, and WhiteNoise collects/serves static files. These are deployment building blocks, not proof of a production-ready environment. Before deployment:

- Set a unique high-entropy `SECRET_KEY`, `DEBUG=false`, production `ALLOWED_HOSTS`, and appropriate CSRF trusted origins. Run `python manage.py check --deploy` with production settings.
- Use managed PostgreSQL with backups, connection limits, migrations run as a controlled release step, and a tested restore procedure. Do not use SQLite for production traffic.
- Provide durable media/object storage. The current default media backend is local filesystem storage, which is not durable across ephemeral containers without a persistent volume or storage adapter.
- Configure Redis and independently managed web, worker, and scheduler processes where required. Monitor task failures and prevent multiple active beat schedulers from dispatching duplicate periodic work.
- Configure HTTPS, secure cookies, email delivery, logs/error monitoring, health checks, dependency/security scanning, and operational alerts.
- Review personal data access, retention, consent, and backup handling. Use synthetic data for recruiter demos; do not expose real youth records.
- Verify every dashboard metric against its documented definition and a known dataset. Review AI-generated output and do not treat heuristic risk scores as diagnoses or automated decisions.

The documentation's Vercel + FastAPI + Supabase topology describes a proposed separate-stack design. The active project here is Django; do not deploy it as that topology without implementing and validating the integration boundary first.

## Recruiter Demo and Project Pitch

### Short Pitch

> I built a Django-based youth management platform that organizes regional and branch operations around role-scoped workflows. It combines youth and department administration, events and attendance, finance records, and ORM-backed analytics in a server-rendered application, with HTMX interactions and optional AI-assisted insights. I focused on keeping authorization in the server-side data path, making workflows testable, and separating implemented capabilities from future architecture plans.

### Suggested Demo Flow

1. Sign in with a demo Super Admin account and show the regional dashboard and its source-backed metrics.
2. Open the Departments page; show branch filtering, search, coordinator scope, Youth-based leader choices, and activate/deactivate behavior.
3. Switch to a coordinator account and demonstrate that branch boundaries apply to reads and writes, not just navigation.
4. Show a Youth lifecycle workflow, an event RSVP/attendance workflow, and an analytics CSV export.
5. Open AI & Insights; demonstrate provider-offline fallback or a configured provider, then explain the limitations of a small-data linear forecast and rule-based risk score.
6. Close with test output, CI checks, and a candid production-readiness checklist.

Prepare synthetic demo records, separate accounts for each role, and a short script. Do not put credentials, API keys, or real personal records in a public repository or screen recording.

## Documentation

- [Django implementation source of truth](../docs/DJANGO_SOURCE_OF_TRUTH.md)
- [Project overview and product roles](../docs/phase-00-project-overview.md)
- [System architecture](../docs/phase-01-system-architecture.md)
- [Data model design](../docs/phase-03-database-schema.md)
- [Authentication and RBAC design](../docs/phase-05-auth-flow.md)
- [Core module specifications](../docs/phase-06-core-modules.md)
- [AI/ML design and roadmap](../docs/phase-09-ai-ml-integration.md)
- [Security guidance](../docs/phase-10-security.md)
- [Deployment design](../docs/phase-11-deployment.md)
- [CI/CD and Docker design](../docs/phase-12-cicd-docker.md)
- [Analytics task brief](../TASK_Analytics.md)

When design documents conflict with this repository's runtime configuration, URLs, models, migrations, tests, and [Django source-of-truth document](../docs/DJANGO_SOURCE_OF_TRUTH.md), verify the running code and document the discrepancy before relying on the older proposal.
