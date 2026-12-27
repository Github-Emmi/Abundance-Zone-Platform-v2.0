# Phase 10 — Security Implementation

> **Abundance Zone Youth Management Platform**
> Security Model: OWASP Top 10 | RBAC | JWT | bcrypt | Input Validation | Audit Logging

---

## 1. Security Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                   SECURITY LAYERS                               │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  PERIMETER: TLS/HTTPS, CORS, Trusted Host Middleware    │   │
│  └─────────────────────────────────────────────────────────┘   │
│                          ↓                                      │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  RATE LIMITING: Per endpoint, per IP, per user          │   │
│  └─────────────────────────────────────────────────────────┘   │
│                          ↓                                      │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  AUTHENTICATION: JWT HS256 + Refresh Token rotation     │   │
│  └─────────────────────────────────────────────────────────┘   │
│                          ↓                                      │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  AUTHORIZATION: RBAC + Branch Isolation (RLS)           │   │
│  └─────────────────────────────────────────────────────────┘   │
│                          ↓                                      │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  INPUT VALIDATION: Pydantic v2 schemas + Zod (frontend) │   │
│  └─────────────────────────────────────────────────────────┘   │
│                          ↓                                      │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  DATA LAYER: Parameterized queries (SQLAlchemy ORM)      │   │
│  │              PostgreSQL RLS policies                     │   │
│  └─────────────────────────────────────────────────────────┘   │
│                          ↓                                      │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  AUDIT LOGGING: All mutations tracked in AuditLog table │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

---

## 2. OWASP Top 10 Mitigations

| # | Vulnerability                           | Mitigation Applied                                                                        |
|---|-----------------------------------------|-------------------------------------------------------------------------------------------|
| A01| Broken Access Control                  | RBAC middleware, branch isolation, `require_role()` dependency, PostgreSQL RLS            |
| A02| Cryptographic Failures                 | bcrypt (12 rounds), JWT HS256, HTTPS-only, secrets in env vars, no sensitive data in logs |
| A03| Injection (SQLi, XSS, etc.)            | SQLAlchemy ORM (parameterized), Pydantic validation, Zod (frontend), HTML sanitization    |
| A04| Insecure Design                        | Clean Architecture separation, DDD bounded contexts, minimal attack surface               |
| A05| Security Misconfiguration              | Docs disabled in production, restrictive CORS, no default credentials, env-based config   |
| A06| Vulnerable & Outdated Components       | `pip audit` in CI, `npm audit` in CI, Dependabot alerts                                  |
| A07| Identification & Authentication Failures | Email verification required, rate-limited login, refresh token rotation, bcrypt           |
| A08| Software & Data Integrity Failures     | Dependency lock files (`uv.lock`, `package-lock.json`), no untrusted serialization        |
| A09| Security Logging & Monitoring Failures  | AuditLog table, structured logging, suspicious pattern detection                          |
| A10| Server-Side Request Forgery (SSRF)     | Validate & allowlist external URLs (Cloudinary only), no arbitrary URL fetching           |

---

## 3. Security Headers (FastAPI)

```python
# app/api/middleware/security_headers.py
from starlette.middleware.base import BaseHTTPMiddleware
from fastapi import Request, Response

class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)

        # Prevent clickjacking
        response.headers["X-Frame-Options"] = "DENY"
        # Prevent MIME-type sniffing
        response.headers["X-Content-Type-Options"] = "nosniff"
        # Enforce HTTPS
        response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains; preload"
        # Control referrer info
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        # Content Security Policy
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https://res.cloudinary.com; "
            "connect-src 'self' https://api.openai.com; "
            "frame-ancestors 'none';"
        )
        # Remove server fingerprinting
        response.headers.pop("Server", None)
        response.headers.pop("X-Powered-By", None)

        return response
```

---

## 4. Password Hashing (`infrastructure/security/password_hasher.py`)

```python
from passlib.context import CryptContext

class PasswordHasher:
    """Secure password hashing using bcrypt with 12 work factor rounds."""

    _pwd_context = CryptContext(
        schemes=["bcrypt"],
        deprecated="auto",
        bcrypt__rounds=12,
    )

    @classmethod
    def hash(cls, plain_password: str) -> str:
        """Hash a plaintext password. Raises ValueError if too short."""
        if len(plain_password) < 8:
            raise ValueError("Password must be at least 8 characters.")
        return cls._pwd_context.hash(plain_password)

    @classmethod
    def verify(cls, plain_password: str, hashed: str) -> bool:
        """Constant-time comparison to prevent timing attacks."""
        return cls._pwd_context.verify(plain_password, hashed)

    @classmethod
    def needs_rehash(cls, hashed: str) -> bool:
        """True if password was hashed with a deprecated scheme/rounds."""
        return cls._pwd_context.needs_update(hashed)
```

---

## 5. SQL Injection Prevention

All database access uses **SQLAlchemy ORM with parameterized queries**. Raw SQL is never constructed from user input.

```python
# ✅ CORRECT — Parameterized via ORM (safe)
result = await db.execute(
    select(YouthModel).where(
        YouthModel.branch_id == branch_id,      # parameter binding
        YouthModel.fullname.ilike(f"%{search}%") # SQLAlchemy escapes this
    )
)

# ❌ NEVER DO — Raw f-string SQL (vulnerable)
await db.execute(f"SELECT * FROM youths WHERE name = '{user_input}'")
```

### Input Length Constraints (Pydantic schemas)
```python
from pydantic import BaseModel, Field, field_validator
import re

class YouthCreateSchema(BaseModel):
    fullname: str = Field(min_length=2, max_length=100)
    phone: str = Field(min_length=10, max_length=15)
    email: str | None = Field(default=None, max_length=255)
    address: str | None = Field(default=None, max_length=500)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        # Only allow digits, +, spaces, hyphens
        if not re.match(r'^[\d\+\-\s]{10,15}$', v):
            raise ValueError("Invalid phone number format.")
        return v

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str | None) -> str | None:
        if v and "@" not in v:
            raise ValueError("Invalid email address.")
        return v.lower().strip() if v else None
```

---

## 6. File Upload Security (Cloudinary)

```python
# app/infrastructure/external/storage_service.py
import cloudinary.uploader
import magic  # python-magic for true MIME detection
from fastapi import UploadFile, HTTPException

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_RECEIPT_TYPES = {"image/jpeg", "image/png", "image/webp", "application/pdf"}
MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB

class StorageService:

    async def upload_profile_image(self, file: UploadFile, youth_id: str) -> str:
        await self._validate_file(file, ALLOWED_IMAGE_TYPES)
        content = await file.read()

        result = cloudinary.uploader.upload(
            content,
            folder="abundance-zone/profiles",
            public_id=f"youth_{youth_id}",
            overwrite=True,
            transformation=[
                {"width": 400, "height": 400, "crop": "fill", "gravity": "face"},
                {"quality": "auto:good"},
                {"format": "webp"},
            ]
        )
        return result["secure_url"]

    async def upload_receipt(self, file: UploadFile, pledge_id: str) -> str:
        await self._validate_file(file, ALLOWED_RECEIPT_TYPES)
        content = await file.read()

        result = cloudinary.uploader.upload(
            content,
            folder="abundance-zone/receipts",
            public_id=f"receipt_{pledge_id}",
            resource_type="auto",
        )
        return result["secure_url"]

    async def _validate_file(self, file: UploadFile, allowed_types: set):
        # 1. Check size (read first 5MB + 1 byte to detect oversized)
        content = await file.read(MAX_FILE_SIZE_BYTES + 1)
        if len(content) > MAX_FILE_SIZE_BYTES:
            raise HTTPException(413, "File too large. Maximum size is 5 MB.")

        # 2. Detect true MIME type from content (not extension or Content-Type header)
        detected_mime = magic.from_buffer(content, mime=True)
        if detected_mime not in allowed_types:
            raise HTTPException(415, f"File type not allowed: {detected_mime}")

        # 3. Reset file pointer
        await file.seek(0)
```

---

## 7. JWT Security Details

```python
# app/infrastructure/security/jwt_handler.py
from jose import JWTError, jwt
from datetime import datetime, timedelta, timezone
from app.core.config import settings

class JWTHandler:
    ALGORITHM = "HS256"

    @classmethod
    def create_access_token(cls, payload: dict) -> str:
        data = payload.copy()
        data["exp"] = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        data["iat"] = datetime.now(timezone.utc)
        data["type"] = "access"
        return jwt.encode(data, settings.JWT_SECRET_KEY, algorithm=cls.ALGORITHM)

    @classmethod
    def create_refresh_token(cls, user_id: str) -> str:
        """Refresh token contains minimal data — only user_id and expiry."""
        payload = {
            "sub": user_id,
            "exp": datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
            "iat": datetime.now(timezone.utc),
            "type": "refresh",
        }
        return jwt.encode(payload, settings.JWT_REFRESH_SECRET_KEY, algorithm=cls.ALGORITHM)

    @classmethod
    def decode_access_token(cls, token: str) -> dict:
        try:
            payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[cls.ALGORITHM])
            if payload.get("type") != "access":
                raise JWTError("Invalid token type.")
            return payload
        except JWTError:
            raise AuthenticationError("Invalid or expired token.")

    @classmethod
    def decode_refresh_token(cls, token: str) -> str:
        """Returns user_id from a valid refresh token."""
        try:
            payload = jwt.decode(token, settings.JWT_REFRESH_SECRET_KEY, algorithms=[cls.ALGORITHM])
            if payload.get("type") != "refresh":
                raise JWTError("Invalid token type.")
            return payload["sub"]
        except JWTError:
            raise AuthenticationError("Invalid or expired refresh token.")
```

**Security properties:**
- Access tokens expire in **15 minutes** — short window limits breach impact
- Refresh tokens stored in DB — can be revoked server-side
- Refresh tokens use a **separate secret key** — compromise of one key doesn't expose both
- Token type claim (`"type"`) prevents access tokens being used as refresh tokens
- `httpOnly` cookie for refresh token — inaccessible to JavaScript, prevents XSS token theft

---

## 8. Branch Isolation Middleware

```python
# app/api/middleware/branch_isolation.py
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from app.domain.exceptions import ForbiddenError

class BranchIsolationMiddleware(BaseHTTPMiddleware):
    """
    Ensures Branch Coordinators and Department Leaders
    can only access resources belonging to their branch.
    """
    EXEMPT_PATHS = {"/api/v1/auth/", "/health", "/docs", "/redoc"}
    SUPER_ADMIN_BYPASS_ROLES = {"SUPER_ADMIN"}

    async def dispatch(self, request: Request, call_next) -> Response:
        # Skip for exempt paths or unauthenticated requests
        if any(request.url.path.startswith(p) for p in self.EXEMPT_PATHS):
            return await call_next(request)

        user = getattr(request.state, "user", None)
        if not user or user.role in self.SUPER_ADMIN_BYPASS_ROLES:
            return await call_next(request)

        # For branch-scoped roles, inject branch_id into request state
        # Route handlers MUST use request.state.enforced_branch_id if set
        if user.role in {"BRANCH_COORDINATOR", "DEPARTMENT_LEADER", "YOUTH_MEMBER"}:
            request.state.enforced_branch_id = user.branch_id

        return await call_next(request)
```

**In route handlers:**
```python
@router.get("/youths")
async def list_youths(
    request: Request,
    branch_id: str | None = Query(None),
    current_user: User = Depends(get_current_user),
    service: YouthService = Depends(),
):
    # Enforce branch isolation — override query param for non-SA
    effective_branch_id = (
        getattr(request.state, "enforced_branch_id", None) or branch_id
    )
    return await service.list_youths(branch_id=effective_branch_id, ...)
```

---

## 9. Audit Logging

```python
# app/api/middleware/audit_middleware.py
from starlette.middleware.base import BaseHTTPMiddleware
import json

AUDITED_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

class AuditMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        if request.method not in AUDITED_METHODS:
            return await call_next(request)

        # Capture response
        response = await call_next(request)

        # Only log successful mutations
        if 200 <= response.status_code < 300:
            user = getattr(request.state, "user", None)
            await self._write_audit(
                user_id=user.id if user else None,
                branch_id=getattr(user, "branch_id", None) if user else None,
                method=request.method,
                path=str(request.url.path),
                status_code=response.status_code,
            )

        return response

    async def _write_audit(self, **kwargs):
        # Write to AuditLog table asynchronously (non-blocking)
        from app.tasks.analytics import log_audit_entry
        log_audit_entry.delay(**kwargs)
```

**AuditLog columns:** `id`, `user_id`, `branch_id`, `action`, `resource`, `resource_id`, `old_value` (JSONB), `new_value` (JSONB), `ip_address`, `created_at`

---

## 10. Secrets Management

### Environment Variables (Never hardcoded)

```python
# ❌ NEVER DO
JWT_SECRET = "my-hardcoded-secret-12345"

# ✅ ALWAYS via Settings
class Settings(BaseSettings):
    JWT_SECRET_KEY: str  # Required — app fails to start if missing
```

### Secret Generation
```bash
# Generate production-grade secrets
openssl rand -hex 32    # For JWT_SECRET_KEY (256 bits)
openssl rand -hex 32    # For JWT_REFRESH_SECRET_KEY (separate key)
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

### Production Secret Storage
- **Render**: Environment Variables tab (encrypted at rest)
- **Vercel**: Environment Variables (encrypted, per-environment)
- **Never commit `.env` to git** — `.gitignore` includes `.env*` except `.env.example`

---

## 11. CSRF Protection

Since the frontend is a separate origin (Vercel domain ≠ API domain), CSRF via browser forms is mitigated by:
1. **CORS allowlist** — only the Vercel frontend domain can make cross-origin requests
2. **`Authorization: Bearer` header required** — browsers don't auto-send custom headers
3. **Refresh token is httpOnly** — readable only by the same-origin refresh endpoint
4. No `cookie`-only auth flows that browsers could exploit

For extra protection, the refresh endpoint validates the `Origin` header:
```python
@router.post("/auth/refresh")
async def refresh_token(request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    origin = request.headers.get("Origin", "")
    if settings.ENVIRONMENT == "production" and origin not in settings.CORS_ORIGINS:
        raise HTTPException(403, "Invalid origin.")
    ...
```

---

## 12. Login Brute Force Protection

```python
# In auth service — failed login lockout
LOCKOUT_THRESHOLD = 5
LOCKOUT_DURATION = 15 * 60  # 15 minutes

async def login(self, email: str, password: str, db: AsyncSession) -> TokenPair:
    lockout_key = f"login_attempts:{email}"
    attempts = int(await redis_client.get(lockout_key) or 0)

    if attempts >= LOCKOUT_THRESHOLD:
        ttl = await redis_client.ttl(lockout_key)
        raise TooManyRequestsError(f"Account temporarily locked. Try again in {ttl // 60} minutes.")

    user = await self.user_repo.get_by_email(email, db)

    if not user or not PasswordHasher.verify(password, user.password_hash):
        # Increment failed attempt counter
        await redis_client.incr(lockout_key)
        await redis_client.expire(lockout_key, LOCKOUT_DURATION)
        raise InvalidCredentialsError("Invalid email or password.")

    # Success — clear the counter
    await redis_client.delete(lockout_key)

    # Rehash if using outdated bcrypt rounds
    if PasswordHasher.needs_rehash(user.password_hash):
        user.password_hash = PasswordHasher.hash(password)
        await db.flush()

    return await self._issue_tokens(user, db)
```

---

## 13. Frontend Security (Next.js)

### Zod Validation Before API Calls
```typescript
// All forms validated client-side before submission
const loginSchema = z.object({
  email: z.string().email("Invalid email address"),
  password: z.string().min(8, "Password must be at least 8 characters"),
});
```

### Security Headers (next.config.ts)
```typescript
// next.config.ts
const securityHeaders = [
  { key: "X-DNS-Prefetch-Control", value: "on" },
  { key: "X-Frame-Options", value: "SAMEORIGIN" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
];

export default {
  async headers() {
    return [{ source: "/(.*)", headers: securityHeaders }];
  },
};
```

### Never Store Sensitive Data in localStorage
```typescript
// ✅ Access token — in Zustand memory (cleared on page refresh / logout)
// ✅ Refresh token — httpOnly cookie (set by server, never accessible to JS)
// ❌ NEVER store tokens in localStorage — vulnerable to XSS
```
