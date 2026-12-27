# Phase 02 — Technology Stack & Decisions

> **Abundance Zone Youth Management Platform**
> Stack: Next.js 15 + FastAPI + PostgreSQL + Prisma + AI

---

## 1. Stack Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    FULL STACK OVERVIEW                       │
│                                                             │
│  FRONTEND              BACKEND              DATA            │
│  ─────────             ─────────            ────            │
│  Next.js 15            FastAPI              PostgreSQL      │
│  TypeScript            Python 3.12+         Prisma ORM      │
│  Tailwind CSS          SQLAlchemy           Supabase        │
│  ShadCN UI             Pydantic v2          Redis (Cache)   │
│  Zustand               JWT + RBAC           Cloudinary      │
│  TanStack Query        Celery (async)       (media)         │
│                                                             │
│  AI/ML                 DEVOPS               COMMS           │
│  ──────                ──────               ─────           │
│  OpenAI API            Vercel (FE)          Resend (Email)  │
│  Google Gemini         Render (BE)          Twilio/Z-API    │
│  LangChain             GitHub Actions       (WhatsApp)      │
│  Pandas / NumPy        Docker               Firebase (Push) │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. Frontend Stack

### 2.1 Next.js 15 (App Router)

**Why Next.js 15:**
- App Router enables nested layouts, server components, and streaming
- Server-Side Rendering (SSR) for SEO on public-facing pages
- Static generation for marketing/landing pages
- Built-in API routes for lightweight BFF (Backend for Frontend) patterns
- React Server Components reduce client-side JavaScript
- Excellent TypeScript support

**Key Next.js 15 Features Used:**
```
- App Router (layouts, loading, error boundaries)
- Server Components (data fetching without client bundle)
- Client Components (interactive UI with hooks)
- Route Handlers (for webhooks, OAuth callbacks)
- Middleware (auth protection at edge)
- Image Optimization (next/image for profile photos)
- Font Optimization (next/font)
```

### 2.2 TypeScript

**Configuration (`tsconfig.json`):**
```json
{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["dom", "dom.iterable", "esnext"],
    "allowJs": false,
    "skipLibCheck": true,
    "strict": true,
    "noUncheckedIndexedAccess": true,
    "moduleResolution": "bundler",
    "paths": {
      "@/*": ["./src/*"],
      "@/components/*": ["./src/components/*"],
      "@/lib/*": ["./src/lib/*"],
      "@/types/*": ["./src/types/*"],
      "@/hooks/*": ["./src/hooks/*"],
      "@/stores/*": ["./src/stores/*"]
    }
  }
}
```

### 2.3 Tailwind CSS v4

**Setup:**
```css
/* app/globals.css */
@import "tailwindcss";
@import "./themes/ministry-theme.css";
```

**Custom Theme Extension:**
```js
// tailwind.config.ts
const config = {
  theme: {
    extend: {
      colors: {
        brand: {
          50: '#f0f7ff',
          500: '#2563eb',
          900: '#1e3a8a',
        },
        ministry: {
          gold: '#D4AF37',
          purple: '#7C3AED',
        }
      },
      fontFamily: {
        sans: ['Inter', 'sans-serif'],
        heading: ['Geist', 'sans-serif'],
      }
    }
  }
}
```

### 2.4 ShadCN UI

**Why ShadCN over other UI libraries:**
- Radix UI primitives — fully accessible
- Copy-paste components, not a dependency lock-in
- Works natively with Tailwind CSS
- Dark/light mode built-in via CSS variables
- Customizable to ministry aesthetic

**Components Used:**
```
Core UI:        Button, Input, Form, Card, Badge, Avatar
Navigation:     Sidebar, Breadcrumb, NavigationMenu, Tabs
Data Display:   Table, DataTable (TanStack), Chart (Recharts)
Feedback:       Toast, Alert, Dialog, Sheet, Skeleton
Forms:          Select, Combobox, DatePicker, FileUpload
Layout:         Separator, ScrollArea, AspectRatio
```

### 2.5 Zustand (State Management)

**Why Zustand over Redux:**
- Minimal boilerplate
- No Provider wrapping needed
- Excellent TypeScript support
- Works well with Next.js App Router

**Store Structure:**
```typescript
// stores/auth.store.ts
interface AuthStore {
  user: User | null
  accessToken: string | null
  isAuthenticated: boolean
  setUser: (user: User, token: string) => void
  logout: () => void
}

// stores/ui.store.ts
interface UIStore {
  sidebarOpen: boolean
  theme: 'light' | 'dark'
  aiPanelOpen: boolean
  toggleSidebar: () => void
  toggleAIPanel: () => void
}

// stores/branch.store.ts — coordinator context
interface BranchStore {
  currentBranch: Branch | null
  setCurrentBranch: (branch: Branch) => void
}
```

### 2.6 TanStack Query v5

**Why TanStack Query:**
- Declarative server state management
- Automatic caching, background refetching, stale-while-revalidate
- Optimistic updates for UI responsiveness
- Infinite queries for paginated lists

**Usage Pattern:**
```typescript
// hooks/useYouths.ts
export function useYouths(branchId: string) {
  return useQuery({
    queryKey: ['youths', branchId],
    queryFn: () => youthsApi.getAll(branchId),
    staleTime: 2 * 60 * 1000, // 2 minutes
  })
}

export function useCreateYouth() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: youthsApi.create,
    onSuccess: (_, variables) => {
      queryClient.invalidateQueries({ queryKey: ['youths', variables.branchId] })
    }
  })
}
```

---

## 3. Backend Stack

### 3.1 FastAPI

**Why FastAPI:**
- Async-first — high performance (matches NodeJS/Go speeds for I/O-bound work)
- Automatic OpenAPI docs generation (Swagger + ReDoc)
- Native Pydantic integration for request/response validation
- Dependency injection system (critical for clean architecture)
- Perfect for ML/AI integration (same Python ecosystem)
- Type safety enforced at runtime via Pydantic

**FastAPI Version Pinning:**
```
fastapi==0.115.x
uvicorn[standard]==0.30.x
pydantic==2.8.x
```

### 3.2 Python Libraries (`requirements.txt`)

```txt
# ─── Web Framework ─────────────────────────────────────────
fastapi==0.115.5
uvicorn[standard]==0.30.6
python-multipart==0.0.12

# ─── Validation & Serialization ────────────────────────────
pydantic==2.8.2
pydantic-settings==2.4.0
email-validator==2.2.0

# ─── Database & ORM ────────────────────────────────────────
sqlalchemy==2.0.35
asyncpg==0.29.0
alembic==1.13.3
psycopg2-binary==2.9.9

# ─── Auth & Security ───────────────────────────────────────
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4
cryptography==43.0.1

# ─── HTTP Client ───────────────────────────────────────────
httpx==0.27.2
aiohttp==3.10.10

# ─── Caching ───────────────────────────────────────────────
redis==5.1.1
hiredis==3.0.0

# ─── Background Tasks ──────────────────────────────────────
celery==5.4.0
flower==2.0.1

# ─── AI & Machine Learning ─────────────────────────────────
openai==1.51.0
Free Models Router
openrouter/free:
The simplest way to get free inference. openrouter/free is a router that selects free models at random from the models available on OpenRouter. The router smartly filters for models that support features needed for your request such as image understanding, tool calling, structured outputs and more.
google-generativeai==0.8.2
langchain==0.3.4
langchain-openai==0.2.4
pandas==2.2.3
numpy==2.1.2
scikit-learn==1.5.2
pillow==10.4.0

# ─── File Storage ──────────────────────────────────────────
cloudinary==1.41.0
python-magic==0.4.27

# ─── Notifications ─────────────────────────────────────────
resend==2.3.0
twilio==9.3.3

# ─── Utilities ─────────────────────────────────────────────
emmidev-code$ pyenv --version
pyenv 2.6.26 (select python version 3.12)
python-dotenv==1.0.1
tenacity==9.0.0
structlog==24.4.0
rich==13.9.2

# ─── Testing ───────────────────────────────────────────────
pytest==8.3.3
pytest-asyncio==0.24.0
pytest-cov==5.0.0
httpx==0.27.2
factory-boy==3.3.1
faker==30.0.0
```

### 3.3 SQLAlchemy (Async ORM)

> **Note on ORM choice:** While Prisma was specified, Prisma's Python client is still maturing. The recommended approach is:
> - **Prisma** for schema definition, migrations, and type generation
> - **SQLAlchemy async** for runtime database operations in FastAPI
> - This gives you Prisma's excellent schema DSL + SQLAlchemy's production-proven async support

**Alternative:** Use Prisma Python client (`prisma==0.13.1`) if preferring unified Prisma everywhere. Both are documented.

### 3.4 Alembic (Migrations)

Manages database schema version control alongside Prisma schema.

---

## 4. Database Stack

### 4.1 PostgreSQL 16

**Why PostgreSQL:**
- ACID compliance for financial and attendance data
- Row Level Security (RLS) for multi-tenant isolation
- JSON/JSONB columns for flexible AI metadata storage
- Full-text search for youth/member search
- Rich indexing (B-tree, GIN for JSON, partial indexes)
- Excellent with SQLAlchemy async + asyncpg

**Extensions Enabled:**
```sql
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";   -- UUID generation
CREATE EXTENSION IF NOT EXISTS "pg_trgm";     -- Fuzzy text search
CREATE EXTENSION IF NOT EXISTS "pgcrypto";    -- Additional crypto
```

### 4.2 Prisma ORM (Schema & Migrations)

Used primarily for:
- Schema definition (single source of truth)
- Database migration management
- Type generation for documentation

**Prisma Setup:**
```
prisma/
├── schema.prisma        # Full schema definition
├── migrations/          # Migration history
└── seed.ts              # Database seeder
```

### 4.3 Supabase (Hosted PostgreSQL)

**Why Supabase:**
- Fully managed PostgreSQL
- Built-in connection pooling (PgBouncer)
- Storage for media files (alternative to Cloudinary)
- Realtime subscriptions (for live notifications)
- Free tier sufficient for initial launch
- Row Level Security managed via dashboard

**Supabase Features Used:**
```
- PostgreSQL database (primary)
- Supabase Auth (as identity provider — optional)
- Supabase Storage (for profile images, receipts)
- Realtime (for in-app notifications)
- Edge Functions (optional for lightweight serverless)
```

---

## 5. Authentication Stack

### JWT Implementation

```
Access Token:   15 minutes TTL  (stored in memory / httpOnly cookie)
Refresh Token:  7 days TTL      (stored in httpOnly cookie + DB)
Token Type:     Bearer JWT
Algorithm:      HS256 (RS256 for production hardening)
```

### Libraries
```python
python-jose[cryptography]==3.3.0   # JWT creation and verification
passlib[bcrypt]==1.7.4             # Password hashing
```

---

## 6. Email Service

### Recommended: Resend

**Why Resend for Production:**
- Free tier: 3,000 emails/month, 100/day
- Excellent deliverability (built on AWS SES)
- Simple API with Python SDK
- React Email templates support
- No complex SMTP configuration
- Custom domain emails (e.g., `noreply@abundancezone.org`)

**Alternative: SendGrid**
- 100 emails/day free forever
- More established, excellent analytics
- Slightly more complex setup

```python
# infrastructure/external/email_service.py
import resend

resend.api_key = settings.RESEND_API_KEY

async def send_verification_email(to: str, token: str):
    await resend.Emails.send({
        "from": "Abundance Zone <noreply@abundancezone.org>",
        "to": to,
        "subject": "Verify Your Email",
        "html": render_verification_template(token)
    })
```

---

## 7. Notification Stack

### 7.1 WhatsApp — Twilio WhatsApp API

```python
# Free tier: Twilio sandbox for development
# Production: Twilio WhatsApp Business API
# Cost: ~$0.005/message
client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
client.messages.create(
    from_='whatsapp:+14155238886',
    to=f'whatsapp:{phone_number}',
    body=message
)
```

**Alternative: Z-API (Brazilian, more affordable for Africa)** or **Vonage**

### 7.2 In-App Notifications — Supabase Realtime

```typescript
// Real-time notification subscription in Next.js
const channel = supabase
  .channel('notifications')
  .on('postgres_changes', {
    event: 'INSERT',
    schema: 'public',
    table: 'notifications',
    filter: `user_id=eq.${userId}`
  }, (payload) => {
    addNotification(payload.new)
  })
  .subscribe()
```

### 7.3 Push Notifications — Firebase Cloud Messaging (FCM)
- Free tier: Unlimited notifications
- PWA push support for mobile web users
- Used for event reminders and attendance alerts

---

## 8. AI/ML Stack

### 8.1 Primary LLM

| Use Case                     | Provider          | Model                  |
|------------------------------|-------------------|------------------------|
| AI Chat Assistant            | OpenAI            | GPT-4o-mini            |
| Bible verse generation       | OpenAI            | GPT-4o-mini            |
| Receipt OCR + Parsing        | OpenAI            | GPT-4o (vision)        |
| Analytics insights text      | Google Gemini     | gemini-1.5-flash       |
| Attendance prediction (ML)   | scikit-learn      | Random Forest (local)  |

### 8.2 LangChain

Used for:
- RAG (Retrieval Augmented Generation) with church data context
- Memory management for AI assistant conversations
- Tool calling for database queries

### 8.3 Pandas + NumPy + scikit-learn

Used for:
- Attendance trend analysis
- Department performance scoring
- Financial pledge analytics
- Predictive attendance modeling

---

## 9. Media & File Storage

### Cloudinary

**Why Cloudinary:**
- Free tier: 25GB storage, 25GB bandwidth
- Automatic image optimization and transformation
- Profile photo upload with automatic cropping/resizing
- CDN delivery globally

**Usage:**
```python
import cloudinary.uploader

result = cloudinary.uploader.upload(
    file_data,
    folder="abundance-zone/profiles",
    transformation=[
        {'width': 400, 'height': 400, 'crop': 'fill', 'gravity': 'face'}
    ]
)
```

**Alternative: Supabase Storage** (unified with the database service)

---

## 10. Frontend Dependencies (`package.json`)

```json
{
  "dependencies": {
    "next": "^15.0.0",
    "react": "^19.0.0",
    "react-dom": "^19.0.0",
    "typescript": "^5.6.0",

    "tailwindcss": "^4.0.0",
    "@tailwindcss/forms": "^0.5.9",

    "@radix-ui/react-*": "latest",
    "class-variance-authority": "^0.7.0",
    "clsx": "^2.1.1",
    "tailwind-merge": "^2.5.4",
    "lucide-react": "^0.460.0",

    "zustand": "^5.0.0",
    "@tanstack/react-query": "^5.59.0",
    "@tanstack/react-table": "^8.20.0",

    "axios": "^1.7.7",
    "zod": "^3.23.8",
    "react-hook-form": "^7.53.0",
    "@hookform/resolvers": "^3.9.0",

    "recharts": "^2.13.0",
    "date-fns": "^4.1.0",
    "@supabase/supabase-js": "^2.46.0",

    "next-themes": "^0.4.3",
    "sonner": "^1.5.0",
    "vaul": "^1.1.0"
  },
  "devDependencies": {
    "@types/node": "^22.0.0",
    "@types/react": "^19.0.0",
    "eslint": "^9.13.0",
    "eslint-config-next": "^15.0.0",
    "prettier": "^3.3.3",
    "prettier-plugin-tailwindcss": "^0.6.8",
    "@testing-library/react": "^16.0.0",
    "vitest": "^2.1.0",
    "playwright": "^1.48.0"
  }
}
```

---

## 11. Technology Decision Summary

| Category         | Choice           | Rationale                                              |
|------------------|------------------|--------------------------------------------------------|
| Frontend         | Next.js 15       | SSR, App Router, TypeScript, enterprise-ready          |
| UI               | ShadCN + Tailwind| Accessible, customizable, zero lock-in                 |
| State (server)   | TanStack Query   | Automatic caching, background sync, mutations          |
| State (client)   | Zustand          | Minimal boilerplate, TypeScript-first                  |
| Backend          | FastAPI          | Async, Python AI ecosystem, auto-docs, DI              |
| ORM              | SQLAlchemy async | Production-proven, async support, complex queries      |
| Schema/Migrations| Prisma           | Best-in-class schema DSL and migration management      |
| Database         | PostgreSQL       | ACID, RLS, JSON, full-text search                      |
| Hosting (DB)     | Supabase         | Managed PG, realtime, storage, free tier               |
| Email            | Resend           | Best deliverability, simplest API, free tier           |
| WhatsApp         | Twilio           | Reliable, documented, sandbox for dev                  |
| AI               | OpenAI + Gemini  | GPT-4o for complex tasks, Gemini Flash for speed       |
| Media            | Cloudinary       | Image optimization CDN, free tier                      |
| Frontend Deploy  | Vercel           | Zero-config Next.js, edge network                      |
| Backend Deploy   | Render           | Free tier, easy FastAPI deployment, auto-scaling       |
