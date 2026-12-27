# Phase 04 — API Design & Routes

> **Abundance Zone Youth Management Platform**
> API Standard: REST | Framework: FastAPI | Version: v1 | Base URL: `/api/v1`

---

## 1. API Design Principles

- **Versioned**: All routes prefixed with `/api/v1/`
- **Resource-oriented**: Noun-based endpoints, HTTP verbs for actions
- **Consistent responses**: Standardized success and error envelopes
- **RBAC enforced**: Every protected route declares minimum required role
- **Pagination**: All list endpoints support `page`, `page_size`, `sort`, `order`
- **OpenAPI Auto-docs**: Available at `/docs` (Swagger) and `/redoc`

---

## 2. Standard Response Envelopes

### Success Response
```json
{
  "success": true,
  "data": { },
  "meta": {
    "page": 1,
    "page_size": 20,
    "total": 154,
    "total_pages": 8
  },
  "timestamp": "2026-05-12T10:30:00Z"
}
```

### Error Response
```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "One or more fields are invalid.",
    "details": [
      { "field": "email", "message": "Invalid email format." }
    ]
  },
  "timestamp": "2026-05-12T10:30:00Z"
}
```

---

## 3. Authentication Routes

| Method | Endpoint                        | Role     | Description                    |
|--------|---------------------------------|----------|--------------------------------|
| POST   | `/api/v1/auth/register`         | Public   | Register new user              |
| POST   | `/api/v1/auth/login`            | Public   | Login, return access+refresh   |
| POST   | `/api/v1/auth/logout`           | Auth     | Revoke refresh token           |
| POST   | `/api/v1/auth/refresh`          | Auth     | Get new access token           |
| POST   | `/api/v1/auth/forgot-password`  | Public   | Send reset email               |
| POST   | `/api/v1/auth/reset-password`   | Public   | Reset password with token      |
| POST   | `/api/v1/auth/verify-email`     | Public   | Verify email with token        |
| GET    | `/api/v1/auth/me`               | Auth     | Get current user profile       |
| PATCH  | `/api/v1/auth/me`               | Auth     | Update own profile             |
| POST   | `/api/v1/auth/me/avatar`        | Auth     | Upload profile photo           |

### Request/Response Contracts

**POST `/api/v1/auth/login`**
```json
// Request
{ "email": "coordinator@branch.org", "password": "Secure@2026" }

// Response 200
{
  "success": true,
  "data": {
    "access_token": "eyJhbGc...",
    "refresh_token": "eyJhbGc...",
    "token_type": "Bearer",
    "expires_in": 900,
    "user": {
      "id": "uuid",
      "name": "John Doe",
      "email": "coordinator@branch.org",
      "role": "BRANCH_COORDINATOR",
      "branch_id": "uuid",
      "profile_image_url": null
    }
  }
}
```

---

## 4. Branch Routes

| Method | Endpoint                        | Role            | Description                  |
|--------|---------------------------------|-----------------|------------------------------|
| GET    | `/api/v1/branches`              | SUPER_ADMIN     | List all branches            |
| POST   | `/api/v1/branches`              | SUPER_ADMIN     | Create new branch            |
| GET    | `/api/v1/branches/{id}`         | SA, BC (own)    | Get branch details           |
| PATCH  | `/api/v1/branches/{id}`         | SUPER_ADMIN     | Update branch info           |
| DELETE | `/api/v1/branches/{id}`         | SUPER_ADMIN     | Soft-delete branch           |
| POST   | `/api/v1/branches/{id}/coordinator` | SUPER_ADMIN | Assign coordinator          |
| GET    | `/api/v1/branches/{id}/stats`   | SA, BC (own)    | Branch statistics            |
| GET    | `/api/v1/branches/{id}/youths`  | SA, BC (own)    | Branch youth list            |
| GET    | `/api/v1/branches/{id}/departments` | SA, BC (own)| Branch departments list      |

**POST `/api/v1/branches`**
```json
// Request
{
  "name": "Lagos Central Branch",
  "location": "Lagos, Nigeria",
  "address": "5 Church Street, Lagos",
  "phone": "+2348012345678"
}

// Response 201
{
  "success": true,
  "data": {
    "id": "uuid",
    "name": "Lagos Central Branch",
    "location": "Lagos, Nigeria",
    "is_active": true,
    "created_at": "2026-05-12T10:00:00Z"
  }
}
```

---

## 5. Youth Routes

| Method | Endpoint                          | Role           | Description                   |
|--------|-----------------------------------|----------------|-------------------------------|
| GET    | `/api/v1/youths`                  | SA, BC         | List youths (filtered)        |
| POST   | `/api/v1/youths`                  | SA, BC         | Register new youth            |
| GET    | `/api/v1/youths/{id}`             | SA, BC, DL     | Get youth profile             |
| PATCH  | `/api/v1/youths/{id}`             | SA, BC         | Update youth info             |
| DELETE | `/api/v1/youths/{id}`             | SA, BC         | Soft-delete youth             |
| POST   | `/api/v1/youths/{id}/avatar`      | SA, BC         | Upload profile photo          |
| PATCH  | `/api/v1/youths/{id}/department`  | SA, BC         | Assign to department          |
| GET    | `/api/v1/youths/{id}/attendance`  | SA, BC, YOUTH  | Youth attendance history      |
| GET    | `/api/v1/youths/{id}/analytics`   | SA, BC, YOUTH  | AI analytics for youth        |

**Query Parameters for GET `/api/v1/youths`:**
```
?branch_id=uuid          # Filter by branch (SA only)
?department_id=uuid      # Filter by department
?membership_status=ACTIVE
?gender=MALE
?is_worker=true
?is_baptized=true
?search=John             # Fuzzy name search
?page=1
&page_size=20
&sort=fullname
&order=asc
```

**POST `/api/v1/youths`**
```json
// Request
{
  "fullname": "Emmanuel Okafor",
  "email": "emmanuel@example.com",
  "phone": "+2348012345678",
  "gender": "MALE",
  "date_of_birth": "2000-03-15",
  "address": "12 Church Road, Lagos",
  "branch_id": "uuid",
  "department_id": "uuid",
  "is_baptized": true,
  "is_born_again": true,
  "is_worker": false,
  "membership_status": "ACTIVE"
}
```

---

## 6. Department Routes

| Method | Endpoint                                  | Role        | Description                    |
|--------|-------------------------------------------|-------------|--------------------------------|
| GET    | `/api/v1/departments`                     | SA, BC, DL  | List departments               |
| POST   | `/api/v1/departments`                     | SA, BC      | Create department              |
| GET    | `/api/v1/departments/{id}`                | SA, BC, DL  | Get department details         |
| PATCH  | `/api/v1/departments/{id}`                | SA, BC      | Update department              |
| DELETE | `/api/v1/departments/{id}`                | SA, BC      | Delete custom department       |
| POST   | `/api/v1/departments/{id}/leader`         | SA, BC      | Assign department leader       |
| GET    | `/api/v1/departments/{id}/members`        | SA, BC, DL  | Department member list         |
| POST   | `/api/v1/departments/{id}/schedules`      | SA, BC, DL  | Create schedule                |
| GET    | `/api/v1/departments/{id}/schedules`      | SA, BC, DL  | List department schedules      |
| GET    | `/api/v1/departments/{id}/attendance`     | SA, BC, DL  | Department attendance stats    |
| GET    | `/api/v1/departments/{id}/analytics`      | SA, BC      | AI analytics for department    |

---

## 7. Attendance Routes

| Method | Endpoint                                  | Role         | Description                   |
|--------|-------------------------------------------|--------------|-------------------------------|
| GET    | `/api/v1/attendance`                      | SA, BC, DL   | List attendance records       |
| POST   | `/api/v1/attendance/bulk`                 | SA, BC, DL   | Bulk record attendance        |
| GET    | `/api/v1/attendance/{event_id}`           | SA, BC, DL   | Event attendance roster       |
| PATCH  | `/api/v1/attendance/{id}`                 | SA, BC, DL   | Update single record          |
| GET    | `/api/v1/attendance/summary`              | SA, BC       | Summary stats                 |
| GET    | `/api/v1/attendance/heatmap`              | SA, BC       | Heatmap data for dashboard    |

**POST `/api/v1/attendance/bulk`**
```json
// Request
{
  "event_id": "uuid",
  "records": [
    { "youth_id": "uuid", "status": "PRESENT" },
    { "youth_id": "uuid", "status": "ABSENT" },
    { "youth_id": "uuid", "status": "LATE", "notes": "Arrived 30 minutes late" }
  ]
}

// Response 201
{
  "success": true,
  "data": {
    "event_id": "uuid",
    "recorded": 45,
    "present": 38,
    "absent": 5,
    "late": 2,
    "attendance_rate": 88.9
  }
}
```

---

## 8. Events Routes

| Method | Endpoint                          | Role         | Description                   |
|--------|-----------------------------------|--------------|-------------------------------|
| GET    | `/api/v1/events`                  | All Auth     | List events (role-filtered)   |
| POST   | `/api/v1/events`                  | SA, BC       | Create event                  |
| GET    | `/api/v1/events/{id}`             | All Auth     | Get event details             |
| PATCH  | `/api/v1/events/{id}`             | SA, BC (own) | Update event                  |
| DELETE | `/api/v1/events/{id}`             | SA, BC (own) | Cancel/delete event           |
| POST   | `/api/v1/events/{id}/rsvp`        | All Auth     | RSVP to event                 |
| GET    | `/api/v1/events/{id}/rsvps`       | SA, BC       | List RSVPs for event          |
| GET    | `/api/v1/events/recurring`        | SA, BC, DL   | List recurring service events |
| POST   | `/api/v1/events/generate-recurring` | SA         | Generate next N recurring events |

---

## 9. Finance / Pledge Routes

| Method | Endpoint                              | Role       | Description                     |
|--------|---------------------------------------|------------|---------------------------------|
| GET    | `/api/v1/pledges`                     | SA, BC     | List pledges                    |
| POST   | `/api/v1/pledges`                     | SA, BC     | Create pledge for user          |
| GET    | `/api/v1/pledges/{id}`                | SA, BC     | Get pledge details              |
| PATCH  | `/api/v1/pledges/{id}`                | SA, BC     | Update pledge                   |
| POST   | `/api/v1/pledges/{id}/payments`       | SA, BC     | Record manual payment           |
| POST   | `/api/v1/pledges/{id}/receipts`       | SA, BC     | Upload receipt (triggers AI)    |
| GET    | `/api/v1/pledges/summary`             | SA, BC     | Financial summary               |
| GET    | `/api/v1/pledges/leaderboard`         | SA         | Top 10 contributors leaderboard |

**POST `/api/v1/pledges/{id}/receipts`**
```
Content-Type: multipart/form-data
Body: { receipt: File }

// Response 200
{
  "success": true,
  "data": {
    "receipt_url": "https://cdn.cloudinary.com/...",
    "ai_parsed": {
      "amount": 5000.00,
      "date": "2026-05-10",
      "reference": "TXN123456",
      "confidence": 0.97
    },
    "payment_auto_recorded": true,
    "payment_id": "uuid"
  }
}
```

---

## 10. Notification Routes

| Method | Endpoint                              | Role       | Description                      |
|--------|---------------------------------------|------------|----------------------------------|
| GET    | `/api/v1/notifications`               | All Auth   | Get own notifications            |
| PATCH  | `/api/v1/notifications/{id}/read`     | All Auth   | Mark as read                     |
| POST   | `/api/v1/notifications/read-all`      | All Auth   | Mark all as read                 |
| DELETE | `/api/v1/notifications/{id}`          | All Auth   | Delete notification              |
| POST   | `/api/v1/notifications/broadcast`     | SA         | Broadcast to all users/roles     |
| POST   | `/api/v1/notifications/announce`      | SA, BC     | Branch announcement              |
| GET    | `/api/v1/notifications/unread-count`  | All Auth   | Unread notification badge count  |

**POST `/api/v1/notifications/broadcast`**
```json
// Request (Super Admin only)
{
  "title": "Regional Youth Congress 2026",
  "content": "All branches are invited to the annual youth congress...",
  "target_roles": ["BRANCH_COORDINATOR", "DEPARTMENT_LEADER", "YOUTH_MEMBER"],
  "channels": ["IN_APP", "EMAIL", "WHATSAPP"]
}
```

---

## 11. Analytics Routes

| Method | Endpoint                                    | Role     | Description                          |
|--------|---------------------------------------------|----------|--------------------------------------|
| GET    | `/api/v1/analytics/regional`                | SA       | Full regional analytics              |
| GET    | `/api/v1/analytics/branches`                | SA       | All branches analytics comparison    |
| GET    | `/api/v1/analytics/branches/{id}`           | SA, BC   | Single branch analytics              |
| GET    | `/api/v1/analytics/attendance/trends`       | SA, BC   | Attendance trends (30-day update)    |
| GET    | `/api/v1/analytics/attendance/heatmap`      | SA, BC   | Weekly attendance heatmap            |
| GET    | `/api/v1/analytics/departments/leaderboard` | SA, BC   | Top 5 departments                    |
| GET    | `/api/v1/analytics/finance/summary`         | SA       | Regional financial summary           |
| GET    | `/api/v1/analytics/finance/leaderboard`     | SA       | Top 10 contributors per branch       |
| GET    | `/api/v1/analytics/youths/{id}`             | SA, BC, YOUTH | Individual youth analytics      |

---

## 12. AI Routes

| Method | Endpoint                              | Role       | Description                         |
|--------|---------------------------------------|------------|-------------------------------------|
| POST   | `/api/v1/ai/chat`                     | All Auth   | AI floating assistant chat          |
| GET    | `/api/v1/ai/chat/history`             | All Auth   | Past conversation history           |
| POST   | `/api/v1/ai/bible/verse`              | YOUTH      | Generate daily Bible verse          |
| POST   | `/api/v1/ai/bible/explain`            | YOUTH      | Explain a Bible passage             |
| POST   | `/api/v1/ai/insights/refresh`         | SA         | Force refresh AI insights           |
| GET    | `/api/v1/ai/insights/attendance`      | SA, BC     | AI attendance insights              |
| GET    | `/api/v1/ai/insights/financial`       | SA         | AI financial insights               |
| GET    | `/api/v1/ai/sermon/generate`          | SA, BC     | Generate youth teaching/sermon      |
| POST   | `/api/v1/ai/parse-receipt`            | SA, BC     | Parse uploaded receipt image        |

**POST `/api/v1/ai/chat`**
```json
// Request
{
  "message": "Which branch had the lowest attendance this month?",
  "conversation_id": "uuid or null for new"
}

// Response 200
{
  "success": true,
  "data": {
    "conversation_id": "uuid",
    "response": "Based on the attendance data for May 2026, the Surulere branch had the lowest attendance with 62% rate, compared to the regional average of 78%...",
    "sources": ["attendance_data", "branches"],
    "suggestions": [
      "View Surulere branch attendance report",
      "Compare all branches for May 2026"
    ]
  }
}
```

---

## 13. Users / Admin Routes

| Method | Endpoint                              | Role       | Description                          |
|--------|---------------------------------------|------------|--------------------------------------|
| GET    | `/api/v1/users`                       | SA         | List all system users                |
| POST   | `/api/v1/users`                       | SA         | Create user (admin-created)          |
| GET    | `/api/v1/users/{id}`                  | SA         | Get user details                     |
| PATCH  | `/api/v1/users/{id}`                  | SA         | Update user                          |
| PATCH  | `/api/v1/users/{id}/role`             | SA         | Change user role                     |
| POST   | `/api/v1/users/{id}/deactivate`       | SA         | Deactivate user account              |
| GET    | `/api/v1/users/{id}/audit-log`        | SA         | User activity audit log              |

---

## 14. Health & System Routes

| Method | Endpoint              | Role   | Description                 |
|--------|-----------------------|--------|-----------------------------|
| GET    | `/health`             | Public | Service health check        |
| GET    | `/api/v1/system/info` | SA     | System info & version       |

**GET `/health`**
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "timestamp": "2026-05-12T10:30:00Z",
  "services": {
    "database": "healthy",
    "redis": "healthy",
    "ai": "healthy"
  }
}
```

---

## 15. Pagination & Filtering Standard

All list endpoints accept:
```
?page=1              # Default: 1
?page_size=20        # Default: 20, Max: 100
?sort=created_at     # Field to sort by
?order=desc          # asc | desc
?search=keyword      # Full-text search where supported
```

---

## 16. FastAPI Route Implementation Pattern

```python
# api/v1/youths/router.py
from fastapi import APIRouter, Depends, status, Query
from app.application.youths.service import YouthService
from app.api.deps import get_current_user, require_role
from app.schemas.youth import YouthCreate, YouthUpdate, YouthResponse
from app.schemas.common import PaginatedResponse

router = APIRouter(prefix="/youths", tags=["Youth Management"])

@router.get("", response_model=PaginatedResponse[YouthResponse])
async def list_youths(
    branch_id: str | None = Query(None),
    department_id: str | None = Query(None),
    search: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user = Depends(require_role(["SUPER_ADMIN", "BRANCH_COORDINATOR"])),
    service: YouthService = Depends(),
):
    # Branch coordinators can only see their own branch
    if current_user.role == "BRANCH_COORDINATOR":
        branch_id = current_user.branch_id

    return await service.list_youths(
        branch_id=branch_id,
        department_id=department_id,
        search=search,
        page=page,
        page_size=page_size,
    )

@router.post("", response_model=YouthResponse, status_code=status.HTTP_201_CREATED)
async def create_youth(
    payload: YouthCreate,
    current_user = Depends(require_role(["SUPER_ADMIN", "BRANCH_COORDINATOR"])),
    service: YouthService = Depends(),
):
    return await service.create_youth(payload, created_by=current_user.id)
```
