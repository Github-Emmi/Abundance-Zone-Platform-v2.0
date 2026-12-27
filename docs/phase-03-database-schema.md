# Phase 03 — Database Schema & Prisma Models

> **Abundance Zone Youth Management Platform**
> Database: PostgreSQL 16 | Schema Tool: Prisma | ORM: SQLAlchemy Async

---

## 1. Entity Relationship Diagram

```
┌──────────┐     ┌──────────┐     ┌──────────────┐
│  users   │────<│  branches│>────│  departments │
│          │     │          │     │              │
│ id       │     │ id       │     │ id           │
│ name     │     │ name     │     │ name         │
│ email    │     │ location │     │ branch_id ──>│
│ password │     │coord_id─>│     │ leader_id ──>│
│ role     │     └──────────┘     └──────────────┘
│ branch_id│           │                  │
│ dept_id  │           │                  │
└──────────┘           │                  │
     │                 │                  │
     │            ┌────▼─────┐            │
     │            │  youths  │            │
     │            │          │            │
     │            │ id       │            │
     │            │ fullname │            │
     │            │ branch_id│<───────────┤
     │            │ dept_id ─│────────────┘
     │            └────┬─────┘
     │                 │
     │     ┌───────────┴────────────┐
     │     │                        │
     │  ┌──▼──────────┐   ┌─────────▼────┐
     │  │  attendance  │   │    events    │
     │  │              │   │              │
     │  │ youth_id ───>│   │ id           │
     │  │ event_id ───>│   │ title        │
     │  │ status       │   │ branch_id ──>│
     │  │ date         │   │ created_by ─>│
     │  └──────────────┘   └─────────┬────┘
     │                               │
     │  ┌──────────────┐   ┌─────────▼────┐
     └─>│   pledges    │   │     rsvps    │
        │              │   │              │
        │ user_id ────>│   │ event_id ───>│
        │ amount       │   │ user_id ────>│
        │ status       │   │ status       │
        │ project      │   └──────────────┘
        └──────────────┘

     ┌──────────────────┐   ┌──────────────────┐
     │  notifications   │   │   audit_logs     │
     │                  │   │                  │
     │ user_id ────────>│   │ user_id ────────>│
     │ type             │   │ action           │
     │ content          │   │ resource         │
     │ read_at          │   │ timestamp        │
     └──────────────────┘   └──────────────────┘
```

---

## 2. Prisma Schema (Complete)

```prisma
// prisma/schema.prisma

generator client {
  provider        = "prisma-client-js"
  previewFeatures = ["postgresqlExtensions"]
}

datasource db {
  provider   = "postgresql"
  url        = env("DATABASE_URL")
  extensions = [uuidOssp(map: "uuid-ossp"), pgTrgm(map: "pg_trgm")]
}

// ─────────────────────────────────────────────────────────────
// ENUMS
// ─────────────────────────────────────────────────────────────

enum Role {
  SUPER_ADMIN
  BRANCH_COORDINATOR
  DEPARTMENT_LEADER
  YOUTH_MEMBER
}

enum Gender {
  MALE
  FEMALE
}

enum MembershipStatus {
  ACTIVE
  INACTIVE
  SUSPENDED
  TRANSFERRED
}

enum AttendanceStatus {
  PRESENT
  ABSENT
  EXCUSED
  LATE
}

enum EventType {
  SUNDAY_SERVICE
  BIBLE_STUDY
  WORKERS_MEETING
  REVIVAL_HOUR
  YOUTH_VIGIL
  SPECIAL_EVENT
  REGIONAL_MEETING
}

enum NotificationChannel {
  IN_APP
  EMAIL
  WHATSAPP
  PUSH
}

enum NotificationType {
  ANNOUNCEMENT
  REMINDER
  ATTENDANCE_ALERT
  PLEDGE_REMINDER
  EVENT_INVITE
  SYSTEM
}

enum PledgeType {
  MONTHLY
  PROJECT
  PROGRAM
  SPECIAL
}

enum PledgeStatus {
  PENDING
  PARTIAL
  FULFILLED
  CANCELLED
}

enum AuditAction {
  CREATE
  UPDATE
  DELETE
  LOGIN
  LOGOUT
  EXPORT
  ROLE_CHANGE
}

// ─────────────────────────────────────────────────────────────
// USERS
// ─────────────────────────────────────────────────────────────

model User {
  id                 String    @id @default(dbgenerated("uuid_generate_v4()")) @db.Uuid
  name               String    @db.VarChar(100)
  email              String    @unique @db.VarChar(255)
  password           String    @db.VarChar(255)
  role               Role      @default(YOUTH_MEMBER)
  phone              String?   @db.VarChar(20)
  profileImageUrl    String?   @map("profile_image_url")
  isEmailVerified    Boolean   @default(false) @map("is_email_verified")
  isActive           Boolean   @default(true) @map("is_active")
  lastLoginAt        DateTime? @map("last_login_at")
  createdAt          DateTime  @default(now()) @map("created_at")
  updatedAt          DateTime  @updatedAt @map("updated_at")

  // Relations
  branchId           String?   @map("branch_id") @db.Uuid
  branch             Branch?   @relation("BranchMembers", fields: [branchId], references: [id])

  departmentId       String?   @map("department_id") @db.Uuid
  department         Department? @relation("DepartmentMembers", fields: [departmentId], references: [id])

  // Reverse relations
  coordinatedBranch  Branch?   @relation("BranchCoordinator")
  ledDepartment      Department? @relation("DepartmentLeader")
  refreshTokens      RefreshToken[]
  notifications      Notification[]
  pledges            Pledge[]
  rsvps              RSVP[]
  auditLogs          AuditLog[]
  createdEvents      Event[]   @relation("EventCreator")
  emailVerifications EmailVerification[]

  @@map("users")
  @@index([email])
  @@index([branchId])
  @@index([role])
}

// ─────────────────────────────────────────────────────────────
// AUTH TOKENS
// ─────────────────────────────────────────────────────────────

model RefreshToken {
  id          String    @id @default(dbgenerated("uuid_generate_v4()")) @db.Uuid
  token       String    @unique @db.VarChar(512)
  userId      String    @map("user_id") @db.Uuid
  user        User      @relation(fields: [userId], references: [id], onDelete: Cascade)
  expiresAt   DateTime  @map("expires_at")
  isRevoked   Boolean   @default(false) @map("is_revoked")
  ipAddress   String?   @map("ip_address") @db.VarChar(45)
  userAgent   String?   @map("user_agent")
  createdAt   DateTime  @default(now()) @map("created_at")

  @@map("refresh_tokens")
  @@index([userId])
  @@index([token])
}

model EmailVerification {
  id        String    @id @default(dbgenerated("uuid_generate_v4()")) @db.Uuid
  userId    String    @map("user_id") @db.Uuid
  user      User      @relation(fields: [userId], references: [id], onDelete: Cascade)
  token     String    @unique @db.VarChar(255)
  expiresAt DateTime  @map("expires_at")
  usedAt    DateTime? @map("used_at")
  createdAt DateTime  @default(now()) @map("created_at")

  @@map("email_verifications")
}

model PasswordResetToken {
  id        String    @id @default(dbgenerated("uuid_generate_v4()")) @db.Uuid
  email     String    @db.VarChar(255)
  token     String    @unique @db.VarChar(255)
  expiresAt DateTime  @map("expires_at")
  usedAt    DateTime? @map("used_at")
  createdAt DateTime  @default(now()) @map("created_at")

  @@map("password_reset_tokens")
  @@index([email])
}

// ─────────────────────────────────────────────────────────────
// BRANCHES
// ─────────────────────────────────────────────────────────────

model Branch {
  id            String    @id @default(dbgenerated("uuid_generate_v4()")) @db.Uuid
  name          String    @unique @db.VarChar(100)
  location      String    @db.VarChar(255)
  address       String?   @db.VarChar(500)
  phone         String?   @db.VarChar(20)
  description   String?   @db.Text
  logoUrl       String?   @map("logo_url")
  isActive      Boolean   @default(true) @map("is_active")
  foundedAt     DateTime? @map("founded_at")
  createdAt     DateTime  @default(now()) @map("created_at")
  updatedAt     DateTime  @updatedAt @map("updated_at")

  // Coordinator
  coordinatorId String?   @unique @map("coordinator_id") @db.Uuid
  coordinator   User?     @relation("BranchCoordinator", fields: [coordinatorId], references: [id])

  // Reverse relations
  members       User[]    @relation("BranchMembers")
  youths        Youth[]
  departments   Department[]
  events        Event[]
  announcements Announcement[]

  @@map("branches")
  @@index([coordinatorId])
}

// ─────────────────────────────────────────────────────────────
// DEPARTMENTS
// ─────────────────────────────────────────────────────────────

model Department {
  id          String    @id @default(dbgenerated("uuid_generate_v4()")) @db.Uuid
  name        String    @db.VarChar(100)
  description String?   @db.Text
  isDefault   Boolean   @default(false) @map("is_default")
  isActive    Boolean   @default(true) @map("is_active")
  createdAt   DateTime  @default(now()) @map("created_at")
  updatedAt   DateTime  @updatedAt @map("updated_at")

  // Branch relation
  branchId    String    @map("branch_id") @db.Uuid
  branch      Branch    @relation(fields: [branchId], references: [id], onDelete: Cascade)

  // Leader relation
  leaderId    String?   @unique @map("leader_id") @db.Uuid
  leader      User?     @relation("DepartmentLeader", fields: [leaderId], references: [id])

  // Reverse relations
  members     User[]    @relation("DepartmentMembers")
  youths      Youth[]
  schedules   DepartmentSchedule[]

  @@unique([name, branchId])
  @@map("departments")
  @@index([branchId])
}

model DepartmentSchedule {
  id           String    @id @default(dbgenerated("uuid_generate_v4()")) @db.Uuid
  title        String    @db.VarChar(200)
  description  String?   @db.Text
  scheduledAt  DateTime  @map("scheduled_at")
  venue        String?   @db.VarChar(255)
  departmentId String    @map("department_id") @db.Uuid
  department   Department @relation(fields: [departmentId], references: [id], onDelete: Cascade)
  createdAt    DateTime  @default(now()) @map("created_at")
  updatedAt    DateTime  @updatedAt @map("updated_at")

  @@map("department_schedules")
  @@index([departmentId])
}

// ─────────────────────────────────────────────────────────────
// YOUTHS
// ─────────────────────────────────────────────────────────────

model Youth {
  id               String          @id @default(dbgenerated("uuid_generate_v4()")) @db.Uuid
  fullname         String          @db.VarChar(150)
  email            String?         @db.VarChar(255)
  phone            String?         @db.VarChar(20)
  gender           Gender
  dateOfBirth      DateTime?       @map("date_of_birth")
  address          String?         @db.Text
  profileImageUrl  String?         @map("profile_image_url")

  // Spiritual status
  membershipStatus MembershipStatus @default(ACTIVE) @map("membership_status")
  isBaptized       Boolean         @default(false) @map("is_baptized")
  isBornAgain      Boolean         @default(false) @map("is_born_again")
  isWorker         Boolean         @default(false) @map("is_worker")
  savedAt          DateTime?       @map("saved_at")
  baptizedAt       DateTime?       @map("baptized_at")

  // Metadata
  joinedAt         DateTime        @default(now()) @map("joined_at")
  createdAt        DateTime        @default(now()) @map("created_at")
  updatedAt        DateTime        @updatedAt @map("updated_at")

  // Branch relation
  branchId         String          @map("branch_id") @db.Uuid
  branch           Branch          @relation(fields: [branchId], references: [id])

  // Department relation
  departmentId     String?         @map("department_id") @db.Uuid
  department       Department?     @relation(fields: [departmentId], references: [id])

  // User account link (optional: youth may have a login account)
  userId           String?         @unique @map("user_id") @db.Uuid

  // Reverse relations
  attendanceRecords Attendance[]

  @@map("youths")
  @@index([branchId])
  @@index([departmentId])
  @@index([membershipStatus])
}

// ─────────────────────────────────────────────────────────────
// EVENTS
// ─────────────────────────────────────────────────────────────

model Event {
  id            String    @id @default(dbgenerated("uuid_generate_v4()")) @db.Uuid
  title         String    @db.VarChar(200)
  description   String?   @db.Text
  eventType     EventType @map("event_type")
  eventDate     DateTime  @map("event_date")
  endDate       DateTime? @map("end_date")
  venue         String?   @db.VarChar(255)
  isRecurring   Boolean   @default(false) @map("is_recurring")
  isRegional    Boolean   @default(false) @map("is_regional")
  targetRoles   Role[]    @map("target_roles")
  maxAttendees  Int?      @map("max_attendees")
  isActive      Boolean   @default(true) @map("is_active")
  createdAt     DateTime  @default(now()) @map("created_at")
  updatedAt     DateTime  @updatedAt @map("updated_at")

  // Branch (null for regional events)
  branchId      String?   @map("branch_id") @db.Uuid
  branch        Branch?   @relation(fields: [branchId], references: [id])

  // Creator
  createdById   String    @map("created_by") @db.Uuid
  createdBy     User      @relation("EventCreator", fields: [createdById], references: [id])

  // Reverse relations
  attendanceRecords Attendance[]
  rsvps         RSVP[]

  @@map("events")
  @@index([branchId])
  @@index([eventDate])
  @@index([eventType])
}

// ─────────────────────────────────────────────────────────────
// ATTENDANCE
// ─────────────────────────────────────────────────────────────

model Attendance {
  id        String           @id @default(dbgenerated("uuid_generate_v4()")) @db.Uuid
  status    AttendanceStatus @default(ABSENT)
  notes     String?          @db.VarChar(500)
  checkedAt DateTime?        @map("checked_at")
  createdAt DateTime         @default(now()) @map("created_at")
  updatedAt DateTime         @updatedAt @map("updated_at")

  // Youth
  youthId   String           @map("youth_id") @db.Uuid
  youth     Youth            @relation(fields: [youthId], references: [id], onDelete: Cascade)

  // Event
  eventId   String           @map("event_id") @db.Uuid
  event     Event            @relation(fields: [eventId], references: [id], onDelete: Cascade)

  // Recorded by
  recordedById String?       @map("recorded_by") @db.Uuid

  @@unique([youthId, eventId])
  @@map("attendance")
  @@index([youthId])
  @@index([eventId])
  @@index([status])
  @@index([createdAt])
}

model RSVP {
  id        String    @id @default(dbgenerated("uuid_generate_v4()")) @db.Uuid
  status    String    @default("ATTENDING") @db.VarChar(20) // ATTENDING | MAYBE | NOT_ATTENDING
  createdAt DateTime  @default(now()) @map("created_at")
  updatedAt DateTime  @updatedAt @map("updated_at")

  eventId   String    @map("event_id") @db.Uuid
  event     Event     @relation(fields: [eventId], references: [id], onDelete: Cascade)

  userId    String    @map("user_id") @db.Uuid
  user      User      @relation(fields: [userId], references: [id], onDelete: Cascade)

  @@unique([eventId, userId])
  @@map("rsvps")
}

// ─────────────────────────────────────────────────────────────
// ANNOUNCEMENTS
// ─────────────────────────────────────────────────────────────

model Announcement {
  id          String    @id @default(dbgenerated("uuid_generate_v4()")) @db.Uuid
  title       String    @db.VarChar(200)
  content     String    @db.Text
  isRegional  Boolean   @default(false) @map("is_regional")
  targetRoles Role[]    @map("target_roles")
  publishedAt DateTime? @map("published_at")
  expiresAt   DateTime? @map("expires_at")
  isPublished Boolean   @default(false) @map("is_published")
  createdAt   DateTime  @default(now()) @map("created_at")
  updatedAt   DateTime  @updatedAt @map("updated_at")

  branchId    String?   @map("branch_id") @db.Uuid
  branch      Branch?   @relation(fields: [branchId], references: [id])

  createdById String    @map("created_by") @db.Uuid

  @@map("announcements")
  @@index([branchId])
  @@index([isRegional])
}

// ─────────────────────────────────────────────────────────────
// PLEDGES / FINANCE
// ─────────────────────────────────────────────────────────────

model Pledge {
  id           String       @id @default(dbgenerated("uuid_generate_v4()")) @db.Uuid
  pledgeType   PledgeType   @map("pledge_type")
  amount       Decimal      @db.Decimal(12, 2)
  amountPaid   Decimal      @default(0) @map("amount_paid") @db.Decimal(12, 2)
  status       PledgeStatus @default(PENDING)
  project      String?      @db.VarChar(200)
  description  String?      @db.Text
  dueDate      DateTime?    @map("due_date")
  period       String?      @db.VarChar(20) // "2026-05" for monthly
  createdAt    DateTime     @default(now()) @map("created_at")
  updatedAt    DateTime     @updatedAt @map("updated_at")

  userId       String       @map("user_id") @db.Uuid
  user         User         @relation(fields: [userId], references: [id])

  payments     Payment[]

  @@map("pledges")
  @@index([userId])
  @@index([status])
  @@index([pledgeType])
}

model Payment {
  id          String    @id @default(dbgenerated("uuid_generate_v4()")) @db.Uuid
  amount      Decimal   @db.Decimal(12, 2)
  receiptUrl  String?   @map("receipt_url")
  receiptData Json?     @map("receipt_data") // AI-parsed receipt data
  notes       String?   @db.VarChar(500)
  paidAt      DateTime  @default(now()) @map("paid_at")
  verifiedAt  DateTime? @map("verified_at")
  verifiedById String?  @map("verified_by") @db.Uuid
  createdAt   DateTime  @default(now()) @map("created_at")

  pledgeId    String    @map("pledge_id") @db.Uuid
  pledge      Pledge    @relation(fields: [pledgeId], references: [id], onDelete: Cascade)

  @@map("payments")
  @@index([pledgeId])
}

// ─────────────────────────────────────────────────────────────
// NOTIFICATIONS
// ─────────────────────────────────────────────────────────────

model Notification {
  id          String              @id @default(dbgenerated("uuid_generate_v4()")) @db.Uuid
  type        NotificationType
  channel     NotificationChannel
  title       String              @db.VarChar(200)
  content     String              @db.Text
  metadata    Json?               // Extra data (event_id, pledge_id, etc.)
  readAt      DateTime?           @map("read_at")
  sentAt      DateTime?           @map("sent_at")
  isDelivered Boolean             @default(false) @map("is_delivered")
  createdAt   DateTime            @default(now()) @map("created_at")

  userId      String              @map("user_id") @db.Uuid
  user        User                @relation(fields: [userId], references: [id], onDelete: Cascade)

  @@map("notifications")
  @@index([userId])
  @@index([readAt])
  @@index([type])
}

// ─────────────────────────────────────────────────────────────
// AUDIT LOGS
// ─────────────────────────────────────────────────────────────

model AuditLog {
  id           String      @id @default(dbgenerated("uuid_generate_v4()")) @db.Uuid
  action       AuditAction
  resource     String      @db.VarChar(100) // "youth", "branch", "attendance", etc.
  resourceId   String?     @map("resource_id") @db.Uuid
  oldValues    Json?       @map("old_values")
  newValues    Json?       @map("new_values")
  ipAddress    String?     @map("ip_address") @db.VarChar(45)
  userAgent    String?     @map("user_agent")
  createdAt    DateTime    @default(now()) @map("created_at")

  userId       String      @map("user_id") @db.Uuid
  user         User        @relation(fields: [userId], references: [id])

  @@map("audit_logs")
  @@index([userId])
  @@index([resource, resourceId])
  @@index([createdAt])
}

// ─────────────────────────────────────────────────────────────
// AI INSIGHTS
// ─────────────────────────────────────────────────────────────

model AIInsight {
  id           String    @id @default(dbgenerated("uuid_generate_v4()")) @db.Uuid
  insightType  String    @map("insight_type") @db.VarChar(50) // "attendance", "financial", "department"
  scope        String    @db.VarChar(20) // "regional", "branch", "youth"
  scopeId      String?   @map("scope_id") @db.Uuid
  data         Json      // Structured insight data
  summary      String    @db.Text // AI-generated summary
  generatedAt  DateTime  @default(now()) @map("generated_at")
  validUntil   DateTime  @map("valid_until") // 30-day cache

  @@map("ai_insights")
  @@index([insightType, scope])
  @@index([generatedAt])
}

model AIConversation {
  id          String    @id @default(dbgenerated("uuid_generate_v4()")) @db.Uuid
  userId      String    @map("user_id") @db.Uuid
  messages    Json      // Array of {role, content, timestamp}
  context     Json?     // Relevant platform context at time of conversation
  createdAt   DateTime  @default(now()) @map("created_at")
  updatedAt   DateTime  @updatedAt @map("updated_at")

  @@map("ai_conversations")
  @@index([userId])
}
```

---

## 3. Database Indexes Strategy

```sql
-- Performance indexes for common query patterns

-- Youth search by name (trigram for fuzzy search)
CREATE INDEX idx_youths_fullname_trgm ON youths USING GIN (fullname gin_trgm_ops);
CREATE INDEX idx_users_name_trgm ON users USING GIN (name gin_trgm_ops);

-- Attendance analytics (range queries)
CREATE INDEX idx_attendance_date_range ON attendance (event_id, created_at DESC);
CREATE INDEX idx_attendance_youth_history ON attendance (youth_id, created_at DESC);

-- Financial reporting
CREATE INDEX idx_pledges_period ON pledges (period, branch_via_user);
CREATE INDEX idx_payments_paid_at ON payments (paid_at DESC);

-- Notification delivery
CREATE INDEX idx_notifications_unread ON notifications (user_id, read_at)
  WHERE read_at IS NULL;
```

---

## 4. Database Seeder Structure

```typescript
// prisma/seed.ts

async function main() {
  // 1. Create Super Admin
  await prisma.user.upsert({
    where: { email: 'admin@abundancezone.org' },
    create: {
      name: 'Regional Leader',
      email: 'admin@abundancezone.org',
      password: await hashPassword('admin@2026!'),
      role: 'SUPER_ADMIN',
      isEmailVerified: true,
    }
  })

  // 2. Create default branches
  const branches = ['Lagos Central', 'Victoria Island', 'Surulere', 'Ikeja']
  for (const branchName of branches) {
    await prisma.branch.upsert({
      where: { name: branchName },
      create: { name: branchName, location: 'Lagos, Nigeria' }
    })
  }

  // 3. Seed default departments per branch
  const defaultDepts = ['Choir', 'Ushering', 'Evangelism', 'Prayer Warriors', 'Follow-up', 'Welfare']
  const allBranches = await prisma.branch.findMany()
  for (const branch of allBranches) {
    for (const deptName of defaultDepts) {
      await prisma.department.upsert({
        where: { name_branchId: { name: deptName, branchId: branch.id } },
        create: {
          name: deptName,
          branchId: branch.id,
          isDefault: true,
        }
      })
    }
  }
}
```

---

## 5. Row Level Security Policies

```sql
-- Enable RLS on sensitive tables
ALTER TABLE youths ENABLE ROW LEVEL SECURITY;
ALTER TABLE attendance ENABLE ROW LEVEL SECURITY;
ALTER TABLE pledges ENABLE ROW LEVEL SECURITY;
ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;

-- Super admin sees everything
CREATE POLICY super_admin_all ON youths
  FOR ALL
  USING (
    current_setting('app.user_role', true) = 'SUPER_ADMIN'
  );

-- Branch coordinators see only their branch
CREATE POLICY coordinator_own_branch ON youths
  FOR ALL
  USING (
    current_setting('app.user_role', true) = 'BRANCH_COORDINATOR'
    AND branch_id = current_setting('app.user_branch_id', true)::uuid
  );

-- Users see only their own notifications
CREATE POLICY user_own_notifications ON notifications
  FOR SELECT
  USING (
    user_id = current_setting('app.user_id', true)::uuid
  );
```

---

## 6. Migration Commands Reference

```bash
# Initialize Prisma
npx prisma init

# Generate Prisma client
npx prisma generate

# Create and apply migration
npx prisma migrate dev --name "init_schema"

# Apply migrations in production
npx prisma migrate deploy

# Push schema changes (dev only, no migration file)
npx prisma db push

# Open Prisma Studio (GUI)
npx prisma studio

# Reset database (dev only!)
npx prisma migrate reset

# Run seeder
npx prisma db seed
```

---

## 7. SQLAlchemy Async Models (Backend Runtime)

```python
# infrastructure/database/models/user.py
from sqlalchemy import String, Boolean, DateTime, Enum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from uuid import uuid4
from app.database import Base

class UserModel(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid4()))
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(30), nullable=False, default="YOUTH_MEMBER")
    branch_id: Mapped[str | None] = mapped_column(UUID(as_uuid=False), nullable=True, index=True)
    department_id: Mapped[str | None] = mapped_column(UUID(as_uuid=False), nullable=True)
    is_email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), onupdate=func.now())
```
