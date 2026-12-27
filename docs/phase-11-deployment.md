# Phase 11 — Deployment & Infrastructure

> **Abundance Zone Youth Management Platform**
> Frontend: Vercel | Backend: Render | Database: Supabase | Storage: Cloudinary

---

## 1. Infrastructure Overview

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        PRODUCTION TOPOLOGY                              │
│                                                                         │
│  ┌────────────────────────────────────────────────────────────────┐    │
│  │                        VERCEL (Frontend)                        │    │
│  │   Next.js 15 App Router — Global Edge Network                  │    │
│  │   Domain: app.abundancezone.org                                 │    │
│  │   Auto SSL + CDN + Preview Deployments                          │    │
│  └─────────────────────────┬──────────────────────────────────────┘    │
│                             │ HTTPS API calls                           │
│                             ▼                                           │
│  ┌────────────────────────────────────────────────────────────────┐    │
│  │                    RENDER (Backend)                             │    │
│  │                                                                 │    │
│  │  ┌──────────────────┐  ┌─────────────┐  ┌──────────────────┐  │    │
│  │  │  FastAPI Web Svc  │  │Celery Worker│  │  Celery Beat     │  │    │
│  │  │  api.abundancezone│  │  (tasks)    │  │  (scheduler)     │  │    │
│  │  │  .org             │  │             │  │                  │  │    │
│  │  └────────┬──────────┘  └──────┬──────┘  └──────────────────┘  │    │
│  │           │                    │                                 │    │
│  │  ┌────────▼────────────────────▼──────────────────────────┐    │    │
│  │  │               Redis (Render Redis Managed)              │    │    │
│  │  └────────────────────────────────────────────────────────┘    │    │
│  └────────────────────────────────────────────────────────────────┘    │
│                             │                                           │
│                             │ PostgreSQL (async)                        │
│                             ▼                                           │
│  ┌────────────────────────────────────────────────────────────────┐    │
│  │                     SUPABASE                                    │    │
│  │   PostgreSQL 16 + Row Level Security + Realtime                │    │
│  │   Connection via Supabase connection string (pgbouncer pool)   │    │
│  └────────────────────────────────────────────────────────────────┘    │
│                                                                         │
│  EXTERNAL SERVICES:                                                     │
│   Cloudinary (images/receipts) | Resend (email) | Twilio (WhatsApp)   │
│   OpenAI (AI) | Google AI (Gemini) | Firebase (push notifications)     │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Supabase Setup

### 2.1 Create Supabase Project
1. Go to [supabase.com](https://supabase.com) → New Project
2. Project name: `abundance-zone-platform`
3. Password: (generate strong password, save securely)
4. Region: **closest to Nigeria** → `West EU (London)` or `US East`

### 2.2 Get Connection Strings

In Supabase Dashboard → Settings → Database:

```bash
# For Prisma migrations (direct connection, no pooling)
DATABASE_URL=postgresql://postgres:[PASSWORD]@db.[PROJECT_REF].supabase.co:5432/postgres

# For FastAPI runtime (pooled via pgbouncer — required for serverless/async)
DATABASE_URL=postgresql://postgres.[PROJECT_REF]:[PASSWORD]@aws-0-us-east-1.pooler.supabase.com:6543/postgres?pgbouncer=true
```

### 2.3 Enable Required Extensions

```sql
-- Run in Supabase SQL Editor
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
```

### 2.4 Run Migrations

```bash
# From local development (direct connection)
export DATABASE_URL="postgresql://postgres:[PASSWORD]@db.[REF].supabase.co:5432/postgres"
npx prisma migrate deploy

# Verify tables created
npx prisma studio
```

### 2.5 Enable Row Level Security

```sql
-- Run after migrations — enable RLS on all tenant tables
ALTER TABLE youths ENABLE ROW LEVEL SECURITY;
ALTER TABLE departments ENABLE ROW LEVEL SECURITY;
ALTER TABLE attendance ENABLE ROW LEVEL SECURITY;
ALTER TABLE events ENABLE ROW LEVEL SECURITY;
ALTER TABLE pledges ENABLE ROW LEVEL SECURITY;
ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;

-- Create policies (see phase-03-database-schema.md for full policy SQL)
```

### 2.6 Supabase Realtime

For in-app notifications, enable Realtime replication on the `notifications` table:

```sql
-- In Supabase SQL Editor
ALTER PUBLICATION supabase_realtime ADD TABLE notifications;
```

---

## 3. Vercel Deployment (Frontend)

### 3.1 Connect Repository

1. Go to [vercel.com](https://vercel.com) → New Project
2. Import from GitHub: `your-org/abundance-zone-platform`
3. Root Directory: `frontend/`
4. Framework Preset: **Next.js** (auto-detected)

### 3.2 Environment Variables (Vercel)

Set these in Vercel Dashboard → Project → Settings → Environment Variables:

```bash
# API
NEXT_PUBLIC_API_URL=https://api.abundancezone.org
NEXT_PUBLIC_APP_URL=https://app.abundancezone.org

# Supabase (for Realtime subscriptions only)
NEXT_PUBLIC_SUPABASE_URL=https://[PROJECT_REF].supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=[anon_key]

# Firebase (Push Notifications)
NEXT_PUBLIC_FIREBASE_API_KEY=[key]
NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN=[project].firebaseapp.com
NEXT_PUBLIC_FIREBASE_PROJECT_ID=[project-id]
NEXT_PUBLIC_FIREBASE_APP_ID=[app-id]
NEXT_PUBLIC_FIREBASE_VAPID_KEY=[vapid_key]
```

### 3.3 next.config.ts

```typescript
// frontend/next.config.ts
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Restrict image loading to known hosts
  images: {
    remotePatterns: [
      { hostname: "res.cloudinary.com" },
      { hostname: "lh3.googleusercontent.com" },
    ],
  },

  // Security headers
  async headers() {
    return [
      {
        source: "/(.*)",
        headers: [
          { key: "X-Frame-Options", value: "DENY" },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
        ],
      },
    ];
  },

  // Redirect bare domain to www or subdomain
  async redirects() {
    return [
      {
        source: "/(.*)",
        has: [{ type: "host", value: "abundancezone.org" }],
        destination: "https://app.abundancezone.org/:path*",
        permanent: true,
      },
    ];
  },
};

export default nextConfig;
```

### 3.4 Custom Domain

1. Vercel → Project → Settings → Domains
2. Add: `app.abundancezone.org`
3. In DNS provider, add CNAME: `app` → `cname.vercel-dns.com`
4. Vercel auto-provisions SSL

---

## 4. Render Deployment (Backend)

### 4.1 FastAPI Web Service

1. Go to [render.com](https://render.com) → New Web Service
2. Connect GitHub repo, Root Directory: `backend/`
3. **Build Command:**
   ```bash
   pip install -r requirements.txt
   ```
4. **Start Command:**
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 2
   ```
5. Plan: **Starter** ($7/month) or **Standard** for production

### 4.2 Celery Worker Service

New → Background Worker:
- Root Directory: `backend/`
- Build Command: `pip install -r requirements.txt`
- Start Command: `celery -A app.tasks.celery_app worker --loglevel=info --concurrency=2`

### 4.3 Celery Beat Service

New → Background Worker:
- Start Command: `celery -A app.tasks.celery_app beat --loglevel=info`

### 4.4 Redis (Render Managed)

1. Render Dashboard → New → Redis
2. Plan: **Starter** (free 25MB) or **Standard** ($10/month)
3. Copy `REDIS_URL` (Internal URL for same-region services)

### 4.5 Environment Variables (Render)

Set in Render Dashboard → Web Service → Environment:

```bash
# Application
ENVIRONMENT=production
DEBUG=false
ALLOWED_HOSTS=["api.abundancezone.org"]
CORS_ORIGINS=["https://app.abundancezone.org"]

# Database (Supabase pooler for async)
DATABASE_URL=postgresql://postgres.[PROJECT_REF]:[PASSWORD]@aws-0-us-east-1.pooler.supabase.com:6543/postgres?pgbouncer=true

# Redis
REDIS_URL=[From Render Redis Internal URL]

# JWT
JWT_SECRET_KEY=[openssl rand -hex 32]
JWT_REFRESH_SECRET_KEY=[openssl rand -hex 32]

# Email
RESEND_API_KEY=re_xxxxxxxxxxxx
FROM_EMAIL=noreply@abundancezone.org

# Twilio
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=xxxxxxxxxxxx
TWILIO_WHATSAPP_FROM=whatsapp:+14155238886

# Cloudinary
CLOUDINARY_CLOUD_NAME=abundancezone
CLOUDINARY_API_KEY=xxxxxxxxxxxx
CLOUDINARY_API_SECRET=xxxxxxxxxxxx

# AI
OPENAI_API_KEY=sk-proj-xxxxxxxxxxxx
GOOGLE_AI_API_KEY=AIzaxxxxxxxxxxxx

# Firebase
FIREBASE_CREDENTIALS_PATH=/etc/secrets/firebase-credentials.json
```

### 4.6 Firebase Credentials (Secret File on Render)

1. Render → Web Service → Environment → Secret Files
2. Add file: `/etc/secrets/firebase-credentials.json`
3. Paste Firebase service account JSON content

### 4.7 Custom Domain (API)

1. Render → Web Service → Settings → Custom Domains
2. Add: `api.abundancezone.org`
3. DNS: CNAME `api` → `[service].onrender.com`
4. Render auto-provisions SSL

---

## 5. Production Database Migration

### Migration Workflow

```bash
# 1. On local machine (never run migrate deploy from CI directly on first deploy)
#    Use direct connection (not pooled) for migrations
export DATABASE_URL="postgresql://postgres:[PASSWORD]@db.[REF].supabase.co:5432/postgres"

# 2. Deploy schema
npx prisma migrate deploy

# 3. Verify
npx prisma db pull  # Should show no drift

# 4. Run seed (first time only)
npx prisma db seed
```

### CI-based Migrations (Subsequent Deploys)

After initial setup, migrations run automatically in the GitHub Actions deploy workflow (see Phase 12). The workflow uses the **direct connection string** (not pooler) for migration execution.

---

## 6. Cloudinary Setup

1. Create account at [cloudinary.com](https://cloudinary.com) (free tier: 25 GB)
2. Dashboard → API Keys → Copy `Cloud Name`, `API Key`, `API Secret`
3. Create upload presets:
   - `abundance-zone-profiles`: Mode `signed`, folder `abundance-zone/profiles`, max 2MB, image only
   - `abundance-zone-receipts`: Mode `signed`, folder `abundance-zone/receipts`, max 5MB, image+PDF

---

## 7. Production Checklist

### Pre-Go-Live Checklist

```markdown
## Database
- [ ] Supabase project created in correct region
- [ ] Required PostgreSQL extensions enabled (uuid-ossp, pg_trgm, pgcrypto)
- [ ] Migrations deployed (prisma migrate deploy)
- [ ] RLS enabled on all tenant tables
- [ ] RLS policies created and tested
- [ ] Initial seed data loaded (Super Admin user, Branches, Departments)

## Backend (Render)
- [ ] Web Service deployed and healthy (/health endpoint responds 200)
- [ ] Celery Worker service running
- [ ] Celery Beat service running
- [ ] All environment variables set
- [ ] Firebase credentials secret file uploaded
- [ ] Custom domain api.abundancezone.org configured with SSL
- [ ] CORS_ORIGINS set to production frontend URL only

## Frontend (Vercel)
- [ ] Deployment successful, build passes
- [ ] NEXT_PUBLIC_API_URL points to https://api.abundancezone.org
- [ ] Custom domain app.abundancezone.org configured with SSL
- [ ] All NEXT_PUBLIC_ environment variables set
- [ ] next.config.ts security headers verified

## Security
- [ ] JWT_SECRET_KEY and JWT_REFRESH_SECRET_KEY are production-grade random values
- [ ] API docs disabled (ENVIRONMENT=production)
- [ ] DEBUG=false on Render
- [ ] .env files not committed to git
- [ ] Supabase password stored in secure vault

## Third-party Services
- [ ] Resend email domain verified (abundancezone.org)
- [ ] Twilio WhatsApp number approved and active
- [ ] Cloudinary upload presets configured
- [ ] Firebase project with FCM enabled
- [ ] OpenAI API key has spending limits set

## Monitoring
- [ ] Render alerts configured (service down, restart, etc.)
- [ ] Vercel analytics enabled
- [ ] Supabase database alerts enabled
```
