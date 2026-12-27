# Abundance Zone Django — Source of Truth

**Status:** Active implementation specification
**Architecture:** Django monolith, HTML, Tailwind, HTMX, Alpine.js, GraphQL, Django Channels, Celery/Redis, PostgreSQL
**Method:** Agile delivery with phase-by-phase acceptance criteria

## 1. Product Roles

- `SUPER_ADMIN`: system-wide administration and analytics
- `BRANCH_COORDINATOR`: branch-scoped operations
- `DEPARTMENT_LEADER`: department-scoped operations
- `YOUTH_MEMBER`: personal profile, events, RSVP, attendance and notifications

## 2. Canonical Domain Values

Youth: `PENDING`, `ACTIVE`, `AT_RISK`, `INACTIVE`, `SUSPENDED`, `ARCHIVED`, `REJECTED`, `TERMINATED`.

Events: `SUNDAY_SERVICE`, `BIBLE_STUDY`, `WORKERS_MEETING`, `REVIVAL_HOUR`, `YOUTH_VIGIL`, `SPECIAL_EVENT`, `REGIONAL_MEETING`.

Event statuses: `DRAFT`, `SCHEDULED`, `RESCHEDULED`, `IN_PROGRESS`, `COMPLETED`, `CANCELLED`, `ARCHIVED`.

Attendance: `PENDING_CHECK_IN`, `CHECKED_IN`, `PRESENT`, `EARLY_DEPARTURE`, `ABSENT`, `EXCUSED`, `LATE`.

Pledges: `MONTHLY`, `PROJECT`, `PROGRAM`, `SPECIAL`.

## 3. Super Admin Acceptance Criteria

1. Dashboard is role protected and uses only ORM-backed values.
2. Six KPIs: total youth, active events, attendance rate, revenue, branches and departments.
3. Youth growth, attendance trends, revenue trends and event participation use real grouped data.
4. Recent activity combines youth, event and payment records.
5. Alerts are generated from low attendance and overdue pledges.
6. Branch comparison uses youth, event and verified/unverified payment totals.
7. Date period filters use HTMX without full-page navigation.
8. Manual refresh updates the dashboard partial.
9. CSV export returns a real file download.
10. Loading, empty, error and mobile states are responsive and accessible.

## 4. Agile Backlog

### Sprint 1 — Foundation
Completed: project setup, custom user model, domain models, migrations, authentication, role routing.

### Sprint 2 — Super Admin Dashboard
In progress: live KPIs, charts, activity, alerts, date filters, export and widget preferences.

### Sprint 3 — CRUD Workflows
Youth, branch, department, event, RSVP, attendance, pledge and payment CRUD with Django Forms and HTMX.

### Sprint 4 — Analytics and AI/ML
Real cohort, demographics, revenue, pledge aging, attendance heatmap, forecast and risk models.

### Sprint 5 — Real-Time and Delivery
Notifications, Channels, Celery worker/beat, report exports and scheduled analytics.

### Sprint 6 — Quality and Deployment
Test coverage, blocking CI, migrations, secrets, smoke tests and production deployment.

## 5. Implementation Rules

- No placeholder, hard-coded KPI or mock chart values in production views.
- All mutations use Django CSRF protection and server validation.
- Super Admin data is system-wide; coordinators and leaders must be branch/department scoped.
- Use Decimal for monetary values and timezone-aware datetimes.
- Use TextChoices and database constraints rather than conflicting frontend enums.
- Build server-rendered HTMX partials for dynamic interactions.
- Add tests before marking an Agile story complete.

## 6. Verification

Required for every delivery:

```bash
python manage.py makemigrations --check --dry-run
python manage.py migrate --plan
python manage.py check
pytest -q
ruff check .
```
