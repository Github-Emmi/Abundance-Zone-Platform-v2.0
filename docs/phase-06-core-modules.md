# Phase 06 — Core Modules Breakdown

> **Abundance Zone Youth Management Platform**
> Each module follows the Clean Architecture pattern: Router → Service → Repository → Domain

---

## Module 1: Authentication Module

### Responsibility
Handles all identity operations: registration, login, token lifecycle, password management, email verification.

### Components
```
backend/app/
├── api/v1/auth/
│   ├── router.py           # Route definitions
│   └── schemas.py          # Request/Response Pydantic models
├── application/auth/
│   ├── service.py          # AuthService (use cases)
│   └── dto.py              # Data transfer objects
├── infrastructure/
│   ├── repositories/
│   │   └── user_repository.py
│   └── security/
│       ├── jwt_handler.py
│       └── password_hasher.py
└── domain/entities/
    └── user.py
```

### Key Business Rules
1. Email must be unique across the entire system
2. Password must be: min 8 chars, 1 uppercase, 1 number, 1 special char
3. Unverified emails cannot log in (configurable)
4. Super Admin accounts can only be created via database seeder or by another Super Admin
5. Branch Coordinator accounts are created by Super Admin only
6. Refresh tokens are single-use (rotated on each refresh)

### Email Verification Strategy
```python
# Token: UUID v4, 64-char hex, stored as SHA-256 hash in DB
# Sent: Plain token in URL (only hash stored server-side)
# Expiry: 24 hours
# Link: https://app.abundancezone.org/verify-email?token=PLAIN_TOKEN
```

---

## Module 2: Branch Management Module

### Responsibility
Regional Leader creates and manages branches. Each branch is an isolated administrative unit with its own coordinator, youths, departments, and events.

### Components
```
backend/app/
├── api/v1/branches/
│   ├── router.py
│   └── schemas.py
├── application/branches/
│   ├── service.py          # BranchService
│   └── dto.py
├── infrastructure/repositories/
│   └── branch_repository.py
└── domain/entities/
    └── branch.py
```

### Key Business Rules
1. Branch names must be unique within the region
2. A branch can only have one active coordinator at a time
3. Assigning a coordinator creates a `BRANCH_COORDINATOR` role user linked to the branch
4. Deleting a branch requires reassigning or archiving all youths first
5. Branch statistics are computed on-demand (not pre-aggregated, except analytics cache)

### Branch Statistics Payload
```json
{
  "branch_id": "uuid",
  "name": "Lagos Central",
  "total_youths": 152,
  "active_youths": 138,
  "total_departments": 7,
  "workers_count": 45,
  "baptized_count": 89,
  "born_again_count": 130,
  "attendance_last_30_days": 78.4,
  "pledges_this_month": 125000.00,
  "pledges_fulfilled_rate": 67.2
}
```

---

## Module 3: Youth Management Module

### Responsibility
Complete youth member lifecycle management: registration, profile management, status tracking, department assignment.

### Components
```
backend/app/
├── api/v1/youths/
│   ├── router.py
│   └── schemas.py
├── application/youths/
│   ├── service.py          # YouthService
│   └── dto.py
├── infrastructure/repositories/
│   └── youth_repository.py
└── domain/entities/
    └── youth.py
```

### Youth Profile Fields

| Field             | Type        | Required | Notes                                  |
|-------------------|-------------|----------|----------------------------------------|
| fullname          | string      | Yes      | Full legal name                        |
| email             | string      | No       | Optional (not all youths have email)   |
| phone             | string      | No       | WhatsApp notification target           |
| gender            | enum        | Yes      | MALE / FEMALE                          |
| date_of_birth     | date        | No       | For age calculation                    |
| address           | text        | No       |                                        |
| profile_image     | file        | No       | Uploaded to Cloudinary, max 5MB        |
| membership_status | enum        | Yes      | ACTIVE / INACTIVE / SUSPENDED / TRANSFERRED |
| is_baptized       | bool        | No       | Water baptism status                   |
| is_born_again     | bool        | No       | Salvation status                       |
| is_worker         | bool        | No       | Serving in ministry/department         |
| branch_id         | uuid        | Yes      | Assigned branch                        |
| department_id     | uuid        | No       | Optional department assignment         |

### Image Upload Flow
```python
# 1. Client sends multipart/form-data with image file
# 2. Backend validates: max 5MB, formats: jpg/png/webp
# 3. Upload to Cloudinary with face-crop transformation
# 4. Store public URL in youth.profile_image_url
# 5. Return new URL to client for immediate display
```

### Business Rules
1. A youth belongs to exactly one branch
2. A youth can be in at most one department at a time
3. Branch Coordinators can only manage youths in their branch
4. Transferring a youth to another branch requires Super Admin approval
5. Soft delete: youths are never hard-deleted; membership_status = INACTIVE

---

## Module 4: Department Module

### Responsibility
Department creation, member management, leader assignment, scheduling, and attendance tracking at the department level.

### Components
```
backend/app/
├── api/v1/departments/
│   ├── router.py
│   └── schemas.py
├── application/departments/
│   ├── service.py          # DepartmentService
│   └── dto.py
├── infrastructure/repositories/
│   └── department_repository.py
└── domain/entities/
    └── department.py
```

### Default Departments (Seeded)
| Name             | Is Worker Dept |
|------------------|----------------|
| Choir            | Yes            |
| Ushering         | Yes            |
| Evangelism       | Yes            |
| Prayer Warriors  | Yes            |
| Follow-up        | Yes            |
| Welfare          | Yes            |

### Business Rules
1. Default departments cannot be deleted, only deactivated
2. Branch Coordinators can create custom departments for their branch
3. Department Leader must be a registered user in the same branch
4. A department leader leads only one department at a time
5. Department leaders can only see and manage their own department's members
6. Department membership is tracked via `youths.department_id`

### Department Schedule Features
- Create recurring or one-time schedules (practice sessions, meetings)
- Schedules visible to all department members
- Optional Google Calendar export link generation
- Department Leader can create/manage all schedules

---

## Module 5: Attendance System

### Responsibility
Track attendance across 5 recurring weekly service types, plus special events. Support bulk attendance recording and historical analytics.

### Recurring Event Types
```python
from enum import Enum

class RecurringEventType(str, Enum):
    SUNDAY_SERVICE = "SUNDAY_SERVICE"        # Every Sunday
    BIBLE_STUDY = "BIBLE_STUDY"              # Every Tuesday
    WORKERS_MEETING = "WORKERS_MEETING"      # Every Monday
    REVIVAL_HOUR = "REVIVAL_HOUR"            # Every Wednesday
    YOUTH_VIGIL = "YOUTH_VIGIL"              # Every Thursday
```

### Auto-Generate Recurring Events
```python
# On app start and weekly via Celery cron job:
# Generate next 4 weeks of recurring events for all active branches

async def generate_recurring_events(branch_id: str, weeks_ahead: int = 4):
    today = date.today()
    schedule = {
        RecurringEventType.SUNDAY_SERVICE: 6,    # weekday 6 = Sunday
        RecurringEventType.BIBLE_STUDY: 1,        # Tuesday
        RecurringEventType.WORKERS_MEETING: 0,    # Monday
        RecurringEventType.REVIVAL_HOUR: 2,       # Wednesday
        RecurringEventType.YOUTH_VIGIL: 3,        # Thursday
    }
    for event_type, weekday in schedule.items():
        for week in range(weeks_ahead):
            event_date = next_weekday(today + timedelta(weeks=week), weekday)
            await event_repo.get_or_create(
                branch_id=branch_id,
                event_type=event_type,
                event_date=event_date,
            )
```

### Attendance Recording (Bulk)
```python
# Schema: POST /api/v1/attendance/bulk
class BulkAttendanceRequest(BaseModel):
    event_id: str
    records: list[AttendanceRecord]

class AttendanceRecord(BaseModel):
    youth_id: str
    status: AttendanceStatus  # PRESENT | ABSENT | EXCUSED | LATE
    notes: str | None = None

# Service processes as a single DB transaction for consistency
```

### Attendance Analytics
```python
# Computed metrics:
- attendance_rate = (present + late) / total_enrolled * 100
- trend = compare last 4 weeks vs previous 4 weeks
- per_event_breakdown = {SUNDAY_SERVICE: 82%, BIBLE_STUDY: 67%, ...}
- individual_streak = consecutive weeks present
- most_missed_service = event type with lowest rate
```

---

## Module 6: Program/Event Module

### Responsibility
Create and manage church events and programs, including regional events by the Super Admin and branch events by coordinators.

### Event Creation Rules
| Creator          | Event Scope         | Target Audience                                    |
|------------------|---------------------|---------------------------------------------------|
| Super Admin      | Regional            | All users across all branches                      |
| Super Admin      | Branch-specific     | Any specific branch                                |
| Branch Coordinator| Branch             | Own branch youths and workers                      |
| Department Leader | Department         | Own department members                             |

### Event Model Extensions
```python
class EventCreate(BaseModel):
    title: str
    description: str | None
    event_type: EventType
    event_date: datetime
    end_date: datetime | None
    venue: str | None
    is_regional: bool = False
    branch_id: str | None           # null for regional events
    target_roles: list[UserRole]    # Who receives notifications
    max_attendees: int | None
```

### RSVP System
- Users RSVP via their dashboard (ATTENDING / MAYBE / NOT_ATTENDING)
- Coordinator sees real-time RSVP counts
- Attendance taken after event using the event as context
- Google Calendar integration: Generate ICS file downloadable from event detail

### Program Reminders (Notification Triggers)
```
- T-7 days: Email notification to target audience
- T-1 day:  WhatsApp reminder to attendees
- T-1 hour: In-app push notification
- On creation: In-app notification broadcast
```

---

## Module 7: Financial / Pledge Module

### Responsibility
Track financial commitments (pledges), record payments, process uploaded receipts via AI, and generate financial reports.

### Pledge Types
| Type     | Description                                    | Period |
|----------|------------------------------------------------|--------|
| MONTHLY  | Regular monthly commitment                     | Monthly|
| PROJECT  | Specific project (building fund, equipment)    | One-off|
| PROGRAM  | Event-specific pledge                          | One-off|
| SPECIAL  | Special offering or thanksgiving               | One-off|

### Payment Recording Flow
```
1. Coordinator creates pledge record for youth/member
2. Member makes payment manually (bank transfer, cash, etc.)
3. Receipt (photo/PDF) uploaded by coordinator
4. AI Vision (GPT-4o) parses receipt:
   - Extracts: amount, date, reference number, bank name
   - Returns structured JSON with confidence score
5. If confidence > 0.85: auto-create Payment record
6. If confidence < 0.85: flag for manual review
7. Pledge amountPaid updated
8. Pledge status computed: PENDING → PARTIAL → FULFILLED
```

### AI Receipt Parsing
```python
# infrastructure/external/ai_service.py
async def parse_receipt(image_url: str) -> ReceiptData:
    response = await openai_client.chat.completions.create(
        model="gpt-4o",
        messages=[{
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": """Extract payment details from this receipt.
                    Return JSON with: amount (number), date (ISO),
                    reference (string), bank (string), confidence (0-1).
                    If unclear, set confidence < 0.5."""
                },
                {"type": "image_url", "image_url": {"url": image_url}}
            ]
        }],
        response_format={"type": "json_object"}
    )
    return ReceiptData(**json.loads(response.choices[0].message.content))
```

### Financial Leaderboard (Super Admin)
```python
# Top 10 contributors per branch
# Anonymized option available (show rank but hide name)
# Updated monthly via Celery cron job
# Stored in ai_insights table for fast retrieval

{
  "branch_id": "uuid",
  "period": "2026-05",
  "leaderboard": [
    {"rank": 1, "youth_name": "Emmanuel O.", "total_amount": 85000.00},
    {"rank": 2, "youth_name": "Grace A.", "total_amount": 72000.00},
    ...
  ]
}
```

---

## Module 8: Notification Module

### Responsibility
Deliver notifications across multiple channels: in-app (realtime), email, WhatsApp, and push notifications.

### Notification Architecture
```
Event Trigger (Domain Event)
        ↓
NotificationService.dispatch(event)
        ↓
Resolve target users (by role, branch, or specific user_id)
        ↓
For each channel in target channels:
    ├── IN_APP → Insert to notifications table → Supabase Realtime push
    ├── EMAIL  → Queue Resend API call via Celery
    ├── WHATSAPP → Queue Twilio API call via Celery
    └── PUSH   → Queue FCM notification via Celery
```

### Notification Preferences
```python
# Users can configure their notification preferences:
class NotificationPreferences(BaseModel):
    in_app: bool = True
    email: bool = True
    whatsapp: bool = True
    push: bool = True
    event_reminders: bool = True
    attendance_alerts: bool = True
    pledge_reminders: bool = True
    announcements: bool = True
```

### WhatsApp Message Templates
```
Event Reminder:
"Hi {name}! 🙏 Reminder: {event_title} is happening {when} at {venue}.
Don't forget to attend! — Abundance Zone Youth"

Attendance Alert:
"Hi {name}! We missed you at {event_name} ({date}).
Your attendance rate is now {rate}%. — AZ Youth"

Pledge Reminder:
"Hi {name}! Your pledge of ₦{amount} for {project} is due {date}.
Please make your payment. — AZ Youth Finance"
```

---

## Module 9: Analytics Dashboard

### Responsibility
Aggregate and present meaningful insights to Super Admins and Branch Coordinators via charts, leaderboards, and AI-powered narrative summaries.

### Super Admin Dashboard Widgets

| Widget                          | Data Source                              | Update Frequency |
|---------------------------------|------------------------------------------|------------------|
| Total Youths by Branch          | `youths` table aggregate                 | Real-time        |
| Regional Attendance Rate        | `attendance` + `events` aggregate        | 30-day cache     |
| Branch Comparison Chart         | Per-branch attendance rates              | 30-day cache     |
| Department Leaderboard (Top 5)  | Dept attendance rates                    | 30-day cache     |
| Financial Summary               | `pledges` + `payments` aggregate         | Daily cache      |
| Top 10 Contributors             | `payments` aggregate per user            | Monthly          |
| AI Insight Summary              | Narrative from LLM                       | 30-day cache     |
| New Members This Month          | `youths.joined_at` filter                | Real-time        |

### Branch Coordinator Dashboard Widgets
| Widget                          | Scope        | Update Frequency |
|---------------------------------|--------------|------------------|
| Branch Youth Count              | Own branch   | Real-time        |
| Attendance This Week            | Own branch   | Real-time        |
| Department Summary              | Own branch   | Daily            |
| Upcoming Events                 | Own branch   | Real-time        |
| Pledge Summary                  | Own branch   | Daily            |
| AI Branch Insight               | Own branch   | 30-day cache     |

### Analytics Computation (Celery Tasks)
```python
# tasks/analytics.py

@celery.task
async def compute_regional_analytics():
    """Runs every 30 days and on-demand via Super Admin refresh."""
    insights = await analytics_service.compute_regional()
    await ai_service.generate_narrative(insights)
    await cache_service.store("regional_analytics", insights, ttl=30*24*3600)

@celery.task
async def compute_branch_analytics(branch_id: str):
    """Runs every 30 days per branch."""
    insights = await analytics_service.compute_branch(branch_id)
    await cache_service.store(f"branch_analytics:{branch_id}", insights, ttl=30*24*3600)
```

### Attendance Heatmap Data Format
```json
{
  "weeks": [
    {
      "week": "2026-04-28",
      "days": {
        "Monday": { "event": "Workers Meeting", "rate": 85, "count": 38 },
        "Tuesday": { "event": "Bible Study", "rate": 72, "count": 32 },
        "Wednesday": { "event": "Revival Hour", "rate": 68, "count": 30 },
        "Thursday": { "event": "Youth Vigil", "rate": 61, "count": 27 },
        "Sunday": { "event": "Sunday Service", "rate": 91, "count": 40 }
      }
    }
  ]
}
```
