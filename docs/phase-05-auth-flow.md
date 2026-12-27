# Phase 05 — Authentication Flow & RBAC

> **Abundance Zone Youth Management Platform**
> Auth: JWT Access + Refresh Tokens | Authorization: Role-Based Access Control

---

## 1. Authentication Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                    AUTHENTICATION FLOW                           │
│                                                                 │
│  Client                                Server                   │
│  ──────                                ──────                   │
│  [Login Form]                                                   │
│      │                                                          │
│      │── POST /auth/login ──────────────────────────>          │
│      │                              [Validate credentials]      │
│      │                              [Hash check: bcrypt]        │
│      │                              [Generate tokens]           │
│      │<── 200 {access_token, refresh_token} ──────────         │
│      │                                                          │
│      │  Store: access_token in memory (Zustand)                │
│      │  Store: refresh_token in httpOnly cookie                 │
│      │                                                          │
│      │── GET /api/v1/youths  [Bearer access_token] ─────>     │
│      │                              [Verify JWT signature]      │
│      │                              [Check expiry: 15 min]      │
│      │                              [RBAC: check role]          │
│      │<── 200 {data} ─────────────────────────────────         │
│      │                                                          │
│   [Token expires after 15 min]                                  │
│      │                                                          │
│      │── POST /auth/refresh [httpOnly cookie] ─────────>       │
│      │                              [Validate refresh token]    │
│      │                              [Check DB: not revoked]     │
│      │                              [Issue new access_token]    │
│      │<── 200 {access_token} ─────────────────────────         │
│      │                                                          │
│      │── POST /auth/logout ────────────────────────────>       │
│      │                              [Revoke refresh token in DB]│
│      │<── 200 {success} ──────────────────────────────         │
└─────────────────────────────────────────────────────────────────┘
```

---

## 2. Token Configuration

### Access Token (JWT)
```python
# infrastructure/security/jwt_handler.py

ACCESS_TOKEN_CONFIG = {
    "algorithm": "HS256",
    "expire_minutes": 15,
    "secret_key": settings.JWT_SECRET_KEY,  # 256-bit secret from env
}

ACCESS_TOKEN_PAYLOAD = {
    "sub": "user_id",          # Subject: user UUID
    "role": "BRANCH_COORDINATOR",
    "branch_id": "uuid | null",
    "email": "user@example.com",
    "iat": 1715000000,          # Issued at
    "exp": 1715000900,          # Expires at (+15 min)
    "jti": "unique-token-id",   # JWT ID for blacklisting
}
```

### Refresh Token (JWT stored in DB)
```python
REFRESH_TOKEN_CONFIG = {
    "algorithm": "HS256",
    "expire_days": 7,
    "secret_key": settings.JWT_REFRESH_SECRET_KEY,  # Separate secret
}

REFRESH_TOKEN_PAYLOAD = {
    "sub": "user_id",
    "jti": "unique-refresh-id",  # Stored in refresh_tokens table
    "iat": 1715000000,
    "exp": 1715604800,  # +7 days
}
```

### Token Storage (Security Best Practice)
```
Access Token:   Zustand in-memory store (never localStorage)
                Auto-cleared on page close
                Sent as: Authorization: Bearer <token>

Refresh Token:  httpOnly cookie (not accessible via JS)
                SameSite=Strict, Secure=true in production
                Sent automatically by browser to /auth/refresh
```

---

## 3. FastAPI Auth Implementation

### JWT Handler
```python
# infrastructure/security/jwt_handler.py
from datetime import datetime, timedelta, timezone
from typing import Any
from jose import jwt, JWTError
from app.core.config import settings

class JWTHandler:
    @staticmethod
    def create_access_token(payload: dict[str, Any]) -> str:
        data = payload.copy()
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        data.update({"exp": expire, "iat": datetime.now(timezone.utc)})
        return jwt.encode(data, settings.JWT_SECRET_KEY, algorithm="HS256")

    @staticmethod
    def create_refresh_token(user_id: str) -> str:
        expire = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
        return jwt.encode(
            {"sub": user_id, "exp": expire},
            settings.JWT_REFRESH_SECRET_KEY,
            algorithm="HS256"
        )

    @staticmethod
    def verify_token(token: str, secret: str) -> dict:
        try:
            payload = jwt.decode(token, secret, algorithms=["HS256"])
            return payload
        except JWTError:
            raise InvalidTokenException("Token is invalid or expired.")
```

### Password Hasher
```python
# infrastructure/security/password_hasher.py
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__rounds=12)

class PasswordHasher:
    @staticmethod
    def hash(password: str) -> str:
        return pwd_context.hash(password)

    @staticmethod
    def verify(plain: str, hashed: str) -> bool:
        return pwd_context.verify(plain, hashed)
```

### Auth Dependency (FastAPI)
```python
# api/deps.py
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.infrastructure.security.jwt_handler import JWTHandler
from app.domain.entities.user import UserRole

security = HTTPBearer()

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> CurrentUser:
    token = credentials.credentials
    payload = JWTHandler.verify_token(token, settings.JWT_SECRET_KEY)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid token")

    user = await user_repo.get_by_id(user_id, db)
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")

    return CurrentUser(
        id=user.id,
        role=user.role,
        branch_id=user.branch_id,
        email=user.email,
    )

def require_role(allowed_roles: list[str]):
    async def role_checker(current_user = Depends(get_current_user)):
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail=f"Access denied. Required roles: {', '.join(allowed_roles)}"
            )
        return current_user
    return role_checker
```

---

## 4. Role-Based Access Control (RBAC) System

### Role Hierarchy
```python
# domain/value_objects/role.py
from enum import Enum

class UserRole(str, Enum):
    SUPER_ADMIN = "SUPER_ADMIN"
    BRANCH_COORDINATOR = "BRANCH_COORDINATOR"
    DEPARTMENT_LEADER = "DEPARTMENT_LEADER"
    YOUTH_MEMBER = "YOUTH_MEMBER"

ROLE_HIERARCHY = {
    UserRole.SUPER_ADMIN: 4,
    UserRole.BRANCH_COORDINATOR: 3,
    UserRole.DEPARTMENT_LEADER: 2,
    UserRole.YOUTH_MEMBER: 1,
}
```

### Permission Matrix (Code Implementation)
```python
# domain/permissions.py
PERMISSIONS: dict[str, list[UserRole]] = {
    # Branch permissions
    "branch:create":              [UserRole.SUPER_ADMIN],
    "branch:read_all":            [UserRole.SUPER_ADMIN],
    "branch:read_own":            [UserRole.SUPER_ADMIN, UserRole.BRANCH_COORDINATOR],
    "branch:update":              [UserRole.SUPER_ADMIN],
    "branch:delete":              [UserRole.SUPER_ADMIN],
    "branch:assign_coordinator":  [UserRole.SUPER_ADMIN],

    # Youth permissions
    "youth:create":               [UserRole.SUPER_ADMIN, UserRole.BRANCH_COORDINATOR],
    "youth:read":                 [UserRole.SUPER_ADMIN, UserRole.BRANCH_COORDINATOR, UserRole.DEPARTMENT_LEADER],
    "youth:read_own":             [UserRole.YOUTH_MEMBER],
    "youth:update":               [UserRole.SUPER_ADMIN, UserRole.BRANCH_COORDINATOR],
    "youth:delete":               [UserRole.SUPER_ADMIN, UserRole.BRANCH_COORDINATOR],

    # Department permissions
    "department:create":          [UserRole.SUPER_ADMIN, UserRole.BRANCH_COORDINATOR],
    "department:manage":          [UserRole.SUPER_ADMIN, UserRole.BRANCH_COORDINATOR],
    "department:read":            [UserRole.SUPER_ADMIN, UserRole.BRANCH_COORDINATOR, UserRole.DEPARTMENT_LEADER],

    # Attendance permissions
    "attendance:record":          [UserRole.SUPER_ADMIN, UserRole.BRANCH_COORDINATOR, UserRole.DEPARTMENT_LEADER],
    "attendance:read_branch":     [UserRole.SUPER_ADMIN, UserRole.BRANCH_COORDINATOR],
    "attendance:read_department": [UserRole.DEPARTMENT_LEADER],
    "attendance:read_own":        [UserRole.YOUTH_MEMBER],

    # Analytics permissions
    "analytics:regional":         [UserRole.SUPER_ADMIN],
    "analytics:branch":           [UserRole.SUPER_ADMIN, UserRole.BRANCH_COORDINATOR],
    "analytics:own":              [UserRole.YOUTH_MEMBER],

    # Financial permissions
    "finance:read_regional":      [UserRole.SUPER_ADMIN],
    "finance:manage_branch":      [UserRole.SUPER_ADMIN, UserRole.BRANCH_COORDINATOR],
    "finance:leaderboard":        [UserRole.SUPER_ADMIN],

    # Announcement permissions
    "announcement:broadcast_regional": [UserRole.SUPER_ADMIN],
    "announcement:create_branch": [UserRole.SUPER_ADMIN, UserRole.BRANCH_COORDINATOR],
    "announcement:read":          [UserRole.SUPER_ADMIN, UserRole.BRANCH_COORDINATOR,
                                   UserRole.DEPARTMENT_LEADER, UserRole.YOUTH_MEMBER],

    # AI permissions
    "ai:chat":                    [UserRole.SUPER_ADMIN, UserRole.BRANCH_COORDINATOR,
                                   UserRole.DEPARTMENT_LEADER, UserRole.YOUTH_MEMBER],
    "ai:analytics":               [UserRole.SUPER_ADMIN, UserRole.BRANCH_COORDINATOR],
    "ai:bible":                   [UserRole.YOUTH_MEMBER],
    "ai:sermon":                  [UserRole.SUPER_ADMIN, UserRole.BRANCH_COORDINATOR],

    # Reports
    "report:export":              [UserRole.SUPER_ADMIN],
}

def has_permission(user_role: UserRole, permission: str) -> bool:
    allowed_roles = PERMISSIONS.get(permission, [])
    return user_role in allowed_roles
```

### Branch Isolation Middleware
```python
# api/middleware/branch_isolation.py
async def enforce_branch_isolation(
    resource_branch_id: str,
    current_user: CurrentUser,
):
    """
    Branch Coordinators and Department Leaders can only access
    resources belonging to their assigned branch.
    """
    if current_user.role == UserRole.SUPER_ADMIN:
        return  # Super Admin bypasses all isolation

    if current_user.branch_id != resource_branch_id:
        raise HTTPException(
            status_code=403,
            detail="Access denied: You do not have access to this branch's resources."
        )
```

---

## 5. Registration Flow

```
┌────────────────────────────────────────────────────────────┐
│                   REGISTRATION FLOW                         │
│                                                            │
│  1. User submits registration form                         │
│       ↓                                                    │
│  2. Server validates: email format, password strength,     │
│     required fields, no duplicate email                    │
│       ↓                                                    │
│  3. Password hashed with bcrypt (12 rounds)                │
│       ↓                                                    │
│  4. User record created (is_email_verified = false)        │
│       ↓                                                    │
│  5. Verification token generated (UUID, expires 24h)       │
│  6. Verification email sent via Resend                     │
│       ↓                                                    │
│  7. User clicks email link → POST /auth/verify-email       │
│       ↓                                                    │
│  8. Token validated, user.is_email_verified = true         │
│       ↓                                                    │
│  9. User can now login                                     │
│                                                            │
│  Note: Super Admin creates Branch Coordinator accounts     │
│  manually → Registration only for Youth Members by default │
└────────────────────────────────────────────────────────────┘
```

---

## 6. Password Reset Flow

```
1. User submits email to POST /auth/forgot-password
2. If email exists → generate secure random token (32 bytes hex)
3. Store token hash in password_reset_tokens table (expires 1h)
4. Send reset email with link: https://app.abundancezone.org/reset-password?token=xxx
5. User clicks link → form to enter new password
6. POST /auth/reset-password { token, new_password }
7. Validate token (not expired, not used)
8. Hash new password with bcrypt
9. Update user.password
10. Mark token as used_at = now()
11. Revoke all existing refresh tokens for this user
12. Return success
```

---

## 7. Session Management

### Concurrent Session Handling
```python
# Each login creates a new refresh token entry in the database.
# Users can be logged in from multiple devices simultaneously.
# On logout, only the current device's refresh token is revoked.
# Super Admins can forcefully revoke all sessions for a user.

async def revoke_all_sessions(user_id: str, db: AsyncSession):
    await db.execute(
        update(RefreshTokenModel)
        .where(RefreshTokenModel.user_id == user_id)
        .values(is_revoked=True)
    )
    await db.commit()
```

### Session Metadata
Each refresh token stores:
- `ip_address` — for security audit
- `user_agent` — device/browser identification
- `created_at` — session start time
- `expires_at` — expiry time
- `is_revoked` — manual or automatic revocation

---

## 8. Frontend Auth Implementation (Next.js)

### Middleware (Route Protection)
```typescript
// middleware.ts
import { NextRequest, NextResponse } from 'next/server'
import { verifyJWT } from '@/lib/auth'

const PUBLIC_ROUTES = ['/login', '/forgot-password', '/reset-password', '/verify-email']
const ROLE_ROUTES: Record<string, string[]> = {
  '/dashboard/regional': ['SUPER_ADMIN'],
  '/dashboard/branch': ['BRANCH_COORDINATOR', 'SUPER_ADMIN'],
  '/dashboard/department': ['DEPARTMENT_LEADER', 'BRANCH_COORDINATOR', 'SUPER_ADMIN'],
}

export async function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl

  if (PUBLIC_ROUTES.some(route => pathname.startsWith(route))) {
    return NextResponse.next()
  }

  const token = request.cookies.get('access_token')?.value
  if (!token) {
    return NextResponse.redirect(new URL('/login', request.url))
  }

  const payload = await verifyJWT(token)
  if (!payload) {
    return NextResponse.redirect(new URL('/login', request.url))
  }

  // Role-based route protection
  for (const [route, allowedRoles] of Object.entries(ROLE_ROUTES)) {
    if (pathname.startsWith(route) && !allowedRoles.includes(payload.role)) {
      return NextResponse.redirect(new URL('/unauthorized', request.url))
    }
  }

  return NextResponse.next()
}

export const config = {
  matcher: ['/((?!_next/static|_next/image|favicon.ico|api).*)'],
}
```

### Auth Store (Zustand)
```typescript
// stores/auth.store.ts
import { create } from 'zustand'
import { persist } from 'zustand/middleware'

interface User {
  id: string
  name: string
  email: string
  role: 'SUPER_ADMIN' | 'BRANCH_COORDINATOR' | 'DEPARTMENT_LEADER' | 'YOUTH_MEMBER'
  branchId: string | null
  profileImageUrl: string | null
}

interface AuthStore {
  user: User | null
  accessToken: string | null
  isAuthenticated: boolean

  setAuth: (user: User, accessToken: string) => void
  setAccessToken: (token: string) => void
  logout: () => void
  hasRole: (roles: User['role'][]) => boolean
}

export const useAuthStore = create<AuthStore>()(
  persist(
    (set, get) => ({
      user: null,
      accessToken: null,
      isAuthenticated: false,

      setAuth: (user, accessToken) =>
        set({ user, accessToken, isAuthenticated: true }),

      setAccessToken: (accessToken) =>
        set({ accessToken }),

      logout: () =>
        set({ user: null, accessToken: null, isAuthenticated: false }),

      hasRole: (roles) => {
        const { user } = get()
        return user ? roles.includes(user.role) : false
      },
    }),
    {
      name: 'az-auth',
      partialize: (state) => ({ user: state.user }),
      // NOTE: Do NOT persist accessToken to storage
    }
  )
)
```

### Axios Interceptors (Token Refresh)
```typescript
// lib/api-client.ts
import axios from 'axios'
import { useAuthStore } from '@/stores/auth.store'

const apiClient = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL,
  withCredentials: true, // Send httpOnly cookies
})

// Attach access token to every request
apiClient.interceptors.request.use((config) => {
  const token = useAuthStore.getState().accessToken
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// Handle 401 — auto-refresh token
let isRefreshing = false
let failedQueue: Array<{ resolve: Function; reject: Function }> = []

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config

    if (error.response?.status === 401 && !originalRequest._retry) {
      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject })
        }).then((token) => {
          originalRequest.headers.Authorization = `Bearer ${token}`
          return apiClient(originalRequest)
        })
      }

      originalRequest._retry = true
      isRefreshing = true

      try {
        const { data } = await axios.post('/api/v1/auth/refresh', {}, { withCredentials: true })
        const newToken = data.data.access_token
        useAuthStore.getState().setAccessToken(newToken)
        failedQueue.forEach(({ resolve }) => resolve(newToken))
        originalRequest.headers.Authorization = `Bearer ${newToken}`
        return apiClient(originalRequest)
      } catch {
        failedQueue.forEach(({ reject }) => reject(error))
        useAuthStore.getState().logout()
        window.location.href = '/login'
      } finally {
        isRefreshing = false
        failedQueue = []
      }
    }

    return Promise.reject(error)
  }
)

export default apiClient
```

---

## 9. Email Verification Template

```html
<!-- Resend HTML email template -->
Subject: Verify Your Email — Abundance Zone Youth Platform

<html>
<body style="font-family: Inter, sans-serif; background: #f4f7ff; padding: 40px;">
  <div style="max-width: 600px; margin: 0 auto; background: white; border-radius: 12px; padding: 40px;">
    <img src="https://abundancezone.org/logo.png" height="48" />
    <h2 style="color: #1e3a8a;">Welcome to Abundance Zone Youth Platform</h2>
    <p>Click the button below to verify your email address:</p>
    <a href="{{ verification_url }}"
       style="background: #2563eb; color: white; padding: 12px 24px;
              border-radius: 8px; text-decoration: none; display: inline-block;">
      Verify Email Address
    </a>
    <p style="color: #666; font-size: 14px;">This link expires in 24 hours.</p>
    <p style="color: #666; font-size: 12px;">
      If you did not create this account, please ignore this email.
    </p>
  </div>
</body>
</html>
```

---

## 10. Security Headers for Auth Endpoints

```python
# api/middleware/security_headers.py
from fastapi import Response

AUTH_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "Cache-Control": "no-store",
    "Pragma": "no-cache",
}

# Refresh token cookie settings
REFRESH_TOKEN_COOKIE = {
    "key": "refresh_token",
    "httponly": True,
    "secure": True,         # HTTPS only
    "samesite": "strict",
    "max_age": 7 * 24 * 60 * 60,  # 7 days
    "path": "/api/v1/auth",  # Scoped to auth routes only
}
```
