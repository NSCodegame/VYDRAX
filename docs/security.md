# VYDRAX Platform — Security Architecture

## Overview

VYDRAX is built with a defence-in-depth approach. Security controls are applied at the network layer (CORS, HTTPS), the application layer (input validation, authentication, RBAC), the data layer (parameterised queries, bcrypt hashing), and the audit layer (tamper-resistant logs).

---

## Authentication

### JWT (JSON Web Tokens)

All API endpoints except `/api/auth/login`, `/api/auth/forgot-password`, `/api/auth/reset-password`, and `/health` require a valid `Authorization: Bearer <token>` header.

Tokens are signed using HMAC-SHA256 (`HS256`) with the value of the `SECRET_KEY` environment variable. The token payload carries:

```json
{
  "sub": "<user_id>",
  "role": "<role_name>",
  "exp": <unix_timestamp>
}
```

Default expiry is **8 hours** (`ACCESS_TOKEN_EXPIRE_MINUTES=480`). The expiry period is configurable via `.env`.

Tokens are verified on every request by the `decode_access_token()` function in `app/core/security.py`. Expired or tampered tokens return `401 Unauthorized`.

**Implementation file:** `backend/app/core/security.py`

### Password Hashing

Passwords are hashed with **bcrypt** via the `passlib` library with the default work factor (12 rounds). Plaintext passwords are never logged, stored, or included in API responses.

```python
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
```

The `hashed_password` column in the `users` table stores only the bcrypt hash. The login flow calls `verify_password(plain, hash)` which is constant-time.

### Password Reset

Initiating a password reset (`POST /api/auth/forgot-password`) sends a time-limited token via SMTP email. The endpoint always returns the same success message regardless of whether the email exists, preventing user enumeration.

---

## Role-Based Access Control (RBAC)

### The Six Roles

| Role | Level | Description |
|---|---|---|
| Super Administrator | 6 | Full platform access including user management and system settings |
| Security Administrator | 5 | Manage cameras, incidents, emergency contacts, notifications; view audit logs |
| Surveillance Operator | 4 | Monitor cameras, upload video, manage incidents |
| Emergency Response Operator | 3 | View incidents and emergency contacts; record response actions |
| Organisation Manager | 2 | Edit organisation profile and locations; view-only on incidents |
| Read-only Analyst | 1 | Read access to dashboard, incidents, and analytics; no mutations |

### Permission Matrix

| Action | Super Admin | Sec Admin | Operator | Emerg Resp | Org Mgr | Analyst |
|---|---|---|---|---|---|---|
| Login / view own profile | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| View dashboard & analytics | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| View incidents | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Create / update incidents | ✓ | ✓ | ✓ | — | — | — |
| Verify / resolve incidents | ✓ | ✓ | ✓ | — | — | — |
| Assign incidents | ✓ | ✓ | — | — | — | — |
| Escalate incidents | ✓ | ✓ | — | — | — | — |
| Manage cameras | ✓ | ✓ | ✓ | — | — | — |
| Delete cameras | ✓ | ✓ | — | — | — | — |
| Upload / analyse video | ✓ | ✓ | ✓ | — | — | — |
| View emergency contacts | ✓ | ✓ | ✓ | ✓ | — | — |
| Manage emergency contacts | ✓ | ✓ | — | — | — | — |
| Record response actions | ✓ | ✓ | ✓ | ✓ | — | — |
| Use chatbot | ✓ | ✓ | ✓ | ✓ | — | — |
| Export reports | ✓ | ✓ | ✓ | — | — | — |
| Manage users | ✓ | — | — | — | — | — |
| Edit organisation profile | ✓ | — | — | — | ✓ | — |
| Edit system settings | ✓ | — | — | — | — | — |
| View audit logs | ✓ | ✓ | — | — | — | — |
| Test notifications | ✓ | ✓ | — | — | — | — |

### Enforcement

Role checks are enforced in route handlers via FastAPI dependency injection. The `get_current_user` dependency in `app/core/dependencies.py` decodes the JWT, looks up the user, and validates that the account is active. Role-specific dependencies (e.g. `require_operator`, `require_admin`) are composed on top and return `403 Forbidden` when the role is insufficient.

The chatbot also enforces RBAC when fetching data: it only retrieves records visible to the authenticated user's role.

---

## Input Validation

All request bodies are validated by **Pydantic v2** models defined in `app/schemas/`. Pydantic rejects:
- Missing required fields (returns `422 Unprocessable Entity`).
- Wrong field types.
- Values outside specified constraints (min/max length, regex patterns, enum values).

No raw SQL strings are constructed from user input. All database queries use SQLAlchemy's parameterised query builder, preventing SQL injection.

---

## File Upload Security

Controls applied to all uploads via `POST /api/videos/upload`:

1. **MIME type validation** — the `Content-Type` and file magic bytes are checked. Only `video/mp4`, `video/avi`, `video/x-msvideo`, and `video/webm` are accepted.
2. **Extension whitelist** — only `.mp4`, `.avi`, and `.webm` extensions pass validation.
3. **Size cap** — requests exceeding `MAX_UPLOAD_SIZE` (default 500 MB) are rejected before the file is fully read.
4. **UUID filename** — uploaded files are renamed to `<uuid>.<ext>` and stored in the `uploads/` directory. The original filename is stored in the database but never used as a filesystem path.
5. **Path traversal prevention** — the storage path is constructed exclusively from the UUID and file extension. No user-supplied path components are used.
6. **Storage location** — `uploads/` is not under the web root and is not directly accessible by the application server. It is served as a static mount at `/uploads`.

---

## CORS Policy

CORS is restricted to the origins listed in `CORS_ORIGINS`. The default allows only `localhost:5173`, `localhost:3000`, and `localhost:8080`.

```python
CORS_ORIGINS = ["http://localhost:5173", "http://localhost:3000", "http://localhost:8080"]
```

For production, set `CORS_ORIGINS` to your exact frontend domain (e.g. `https://app.vydrax.example.com`). Do not use wildcard (`*`) in production.

---

## Rate Limiting

Authentication endpoints are rate-limited using `slowapi`:

| Endpoint | Limit |
|---|---|
| `POST /api/auth/login` | 10 requests/minute per IP |
| `POST /api/auth/forgot-password` | 5 requests/minute per IP |

Exceeding the limit returns `429 Too Many Requests`.

---

## Audit Logging

Every security-relevant operation is recorded in the `audit_logs` table. Each entry captures:

- `user_id` — who performed the action
- `action` — action code (e.g. `LOGIN`, `LOGIN_FAILED`, `LOGOUT`, `INCIDENT_CREATED`, `INCIDENT_RESOLVED`, `USER_CREATED`, `SETTINGS_UPDATED`)
- `resource_type` / `resource_id` — what was acted upon
- `ip_address` — client IP
- `user_agent` — browser/client string
- `details` — structured JSON with before/after state for sensitive changes
- `created_at` — UTC timestamp

Audit log rows are append-only: the application never updates or deletes them. They are viewable via `GET /api/admin/audit-logs` by Super Administrators and Security Administrators only.

Events always logged:
- Login success and failure
- Logout
- Password reset initiation and completion
- User creation, modification, and deactivation
- Incident creation, verification, assignment, escalation, and resolution
- Emergency contact creation and deletion
- System settings changes
- Emergency response actions

---

## Demo Mode Safety

When `DEMO_MODE=true` (the default):
- Simulated AI detections are marked `is_simulated=True`.
- No real SMTP email is sent.
- No real SMS is dispatched via Twilio.
- No real LLM API calls are made.
- The UI displays a persistent "Demo Mode" banner.

This ensures that development and demonstration environments never accidentally trigger real external communications.

---

## Secrets Management

All secrets are loaded from environment variables via `.env`. They are never:
- Hardcoded in source code.
- Logged at any log level.
- Included in API responses.
- Committed to version control (`.env` is in `.gitignore`).

Sensitive system settings (`is_sensitive=True`) are masked as `"***"` in `GET /api/admin/settings` responses.

The only default secret in the codebase is the development `SECRET_KEY`, which logs a warning on startup:

```
WARNING: [VYDRAX SECURITY] SECRET_KEY is using the insecure development default.
```

---

## Production Hardening Checklist

Before deploying to production:

- [ ] Generate a strong random `SECRET_KEY`: `python -c "import secrets; print(secrets.token_hex(64))"`
- [ ] Set `DEBUG=false` and `DEMO_MODE=false` in `.env`
- [ ] Switch `DATABASE_URL` to PostgreSQL
- [ ] Restrict `CORS_ORIGINS` to the exact frontend domain
- [ ] Enable HTTPS via a reverse proxy (Nginx, Caddy, or a load balancer); set `SECURE_COOKIES=true`
- [ ] Configure `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD` for real email alerts
- [ ] Configure Twilio credentials (`SMS_API_KEY`, `SMS_API_SECRET`, `SMS_FROM_NUMBER`) for SMS dispatch
- [ ] Configure `LLM_API_KEY` if LLM-powered chatbot is required
- [ ] Set `AI_MODELS_DIR` to a path containing real YOLO weight files
- [ ] Set `DETECTION_CONFIDENCE_THRESHOLD` to an appropriate value for your camera quality (default `0.65`)
- [ ] Enable PostgreSQL SSL (`?sslmode=require` in `DATABASE_URL`)
- [ ] Run `alembic upgrade head` before each deployment
- [ ] Confirm uploads directory is not publicly accessible without authentication
- [ ] Set up log rotation for `uvicorn` stdout
- [ ] Configure a secrets manager (AWS Secrets Manager, HashiCorp Vault) for production credential injection
- [ ] Review and tighten `CORS_ORIGINS` to only your known frontend origins

---

## Known Limitations

- **JWT revocation:** The backend does not maintain a token blacklist. Logout only clears the client-side token. A stolen token remains valid until expiry. Mitigation: use short token lifetimes for sensitive roles and implement a Redis-backed revocation list in a production deployment.
- **No MFA:** Multi-factor authentication is not implemented in the current version.
- **Fire/smoke heuristic:** Colour-based fire and smoke detection produces false positives. All such detections are labelled preliminary and require confirmation by dedicated fire-safety equipment.
- **No facial recognition:** As per design requirements, no facial recognition, biometric identity tracking, or demographic inference is implemented. The AI pipeline detects the presence and behaviour of persons, not their identities.
- **AI outputs are advisory:** All AI detections are presented as decision support. Operators must confirm incidents before emergency actions are taken.
- **Demo credentials:** The seed script creates default accounts (`admin@vydrax.demo` / `Admin@123`). These must be deactivated or have their passwords changed before production deployment.
