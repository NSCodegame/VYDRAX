```
██╗   ██╗██╗   ██╗██████╗ ██████╗  █████╗ ██╗  ██╗
██║   ██║╚██╗ ██╔╝██╔══██╗██╔══██╗██╔══██╗╚██╗██╔╝
██║   ██║ ╚████╔╝ ██║  ██║██████╔╝███████║ ╚███╔╝
╚██╗ ██╔╝  ╚██╔╝  ██║  ██║██╔══██╗██╔══██║ ██╔██╗
 ╚████╔╝    ██║   ██████╔╝██║  ██║██║  ██║██╔╝ ██╗
  ╚═══╝     ╚═╝   ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝

  Tactical Surveillance & Human Safety Intelligence Platform
  v1.0.0 · FastAPI + React + SQLAlchemy · Demo Mode Ready
```

---

## Table of Contents

1. [What is VYDRAX](#1-what-is-vydrax)
2. [Architecture](#2-architecture)
3. [Prerequisites](#3-prerequisites)
4. [Quick Start (Local)](#4-quick-start-local)
5. [Installation — Backend](#5-installation--backend)
6. [Installation — Frontend](#6-installation--frontend)
7. [Environment Variables](#7-environment-variables)
8. [Database Setup](#8-database-setup)
9. [Creating the Admin Account](#9-creating-the-admin-account)
10. [Starting the Application](#10-starting-the-application)
11. [Docker Deployment](#11-docker-deployment)
12. [AI Models](#12-ai-models)
13. [Email Configuration (SMTP)](#13-email-configuration-smtp)
14. [SMS Configuration (Twilio)](#14-sms-configuration-twilio)
15. [LLM / Chatbot Configuration](#15-llm--chatbot-configuration)
16. [Running Tests](#16-running-tests)
17. [Troubleshooting](#17-troubleshooting)
18. [Security Notes](#18-security-notes)
19. [Demo Mode](#19-demo-mode)
20. [API Documentation](#20-api-documentation)
21. [Project Structure](#21-project-structure)
22. [Deployment to Production](#22-deployment-to-production)

---

## 1. What is VYDRAX

VYDRAX is a full-stack AI-powered tactical surveillance and human safety intelligence platform. It enables authorised organisations to:

- **Monitor live and recorded video feeds** from IP cameras, USB cameras, RTSP streams, and uploaded video files.
- **Detect threats automatically** using a modular AI pipeline — people, vehicles, fire/smoke, abandoned objects, falls, fights, loitering, and crowd anomalies.
- **Manage incidents** end-to-end with a human-in-the-loop workflow: auto-creation, verification, assignment, escalation, and resolution.
- **Dispatch real-time alerts** via WebSocket (dashboard), email (SMTP), and SMS (Twilio).
- **Coordinate emergency response** with pre-configured contacts for police, ambulance, fire brigade, and other services.
- **Query the AI chatbot** (VYDRAX Intelligence) using natural language to retrieve incident summaries, camera status, and response history.
- **Export reports** as PDF and CSV, with optional AI-drafted after-action reports.
- **Visualise cameras and incidents** on an interactive map (Leaflet / OpenStreetMap).

### Demo Mode

VYDRAX ships with **demo mode enabled by default** (`DEMO_MODE=true`). In this mode:

- No real AI model weights are required. The pipeline generates clearly-labelled simulated detections (`[SIMULATED]` badge in the UI; `is_simulated=True` in the database).
- The seed script populates the database with demonstration organisations, cameras, locations, incidents, notifications, and six pre-created users.
- No real email, SMS, or LLM API calls are made.
- A notice banner is shown in the UI whenever simulated data is being displayed.

Demo mode is intended for evaluation, development, and integration testing. See [Section 19](#19-demo-mode) for details on what is simulated and how to disable it.

---

## 2. Architecture

### Component Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Browser (React SPA)                          │
│  React 18 · TypeScript · Vite · Tailwind CSS · TanStack Query v5   │
│  REST (axios) ──────────────────────── WebSocket (native)           │
└───────────────────────────┬────────────────────┬────────────────────┘
                            │ HTTP  (5173 dev)    │ WS
                            ▼                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                FastAPI  ·  Uvicorn  ·  Port 8000                    │
│                                                                     │
│  ┌─────────────────┐  ┌──────────────────┐  ┌───────────────────┐  │
│  │  API Routers    │  │  WebSocket /ws   │  │  Static /uploads  │  │
│  │  /api/*         │  │  ConnectionMgr   │  │                   │  │
│  └────────┬────────┘  └────────┬─────────┘  └───────────────────┘  │
│           └────────────────────┘                                    │
│                        │                                            │
│  ┌─────────────────────▼──────────────────────────────────────────┐ │
│  │                     Service Layer                              │ │
│  │  auth · camera · video · incident · notification               │ │
│  │  emergency · chatbot · report · admin · audit · seed           │ │
│  └──────┬────────────────────────────────────────────────────────┘ │
│         │                                                           │
│  ┌──────▼─────────────────────────┐  ┌────────────────────────────┐ │
│  │     AI Detection Pipeline      │  │  Background Workers        │ │
│  │  YOLODetector (yolov8n.pt)     │  │  APScheduler               │ │
│  │  PoseEstimator (yolo-pose)     │  │  · process_pending_videos  │ │
│  │  FireSmokeDetector (heuristic) │  │    (every 30 s)            │ │
│  │  AbandonedObjectDetector       │  │  · alert_dispatcher        │ │
│  │  FallAnalyser                  │  │    (post-incident create)  │ │
│  │  FightAnalyser                 │  └────────────────────────────┘ │
│  │  LoiteringAnalyser             │                                 │
│  │  CrowdAnalyser                 │                                 │
│  │  SimpleIOUTracker              │                                 │
│  │  ThreatClassifier              │                                 │
│  └────────────────────────────────┘                                 │
└─────────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        Data Layer                                   │
│  SQLite (dev) / PostgreSQL 16 (prod)                                │
│  SQLAlchemy 2 async  ·  Alembic migrations  ·  21 tables            │
│  uploads/   (video files, UUID filenames)                           │
│  models/    (YOLO .pt weight files, optional)                       │
└─────────────────────────────────────────────────────────────────────┘
```

### Tech Stack Summary

| Layer | Technology |
|---|---|
| Backend framework | FastAPI 0.115 + Uvicorn 0.30 |
| ORM | SQLAlchemy 2 (async) |
| Migrations | Alembic 1.13 |
| Authentication | HS256 JWT (python-jose) + bcrypt (passlib) |
| AI / computer vision | Ultralytics YOLOv8, OpenCV, NumPy, Pillow |
| Background jobs | APScheduler 3.10 |
| Email | aiosmtplib 3 |
| SMS | Twilio HTTP API |
| PDF reports | ReportLab 4 |
| Rate limiting | slowapi |
| Frontend framework | React 18 + TypeScript 5 + Vite 5 |
| Styling | Tailwind CSS 3 |
| Server state | TanStack Query v5 |
| Charts | Recharts 2 |
| Maps | Leaflet 1.9 + react-leaflet 4 |
| HTTP client | axios 1 |
| Database (dev) | SQLite + aiosqlite |
| Database (prod) | PostgreSQL 16 + asyncpg |
| Containerisation | Docker + Docker Compose |

---

## 3. Prerequisites

### Required

| Dependency | Minimum Version | Notes |
|---|---|---|
| Python | 3.11 | 3.12 also supported |
| Node.js | 18 LTS | 20 LTS recommended |
| npm | 9+ | Bundled with Node 18 |
| Git | any recent | For cloning the repository |

### Optional

| Dependency | Purpose |
|---|---|
| Docker ≥ 24 + Docker Compose v2 | Containerised full-stack deployment |
| PostgreSQL 16 | Production database (SQLite used in development) |
| Redis 7 | Required only for Celery-based task queue (not needed for the default APScheduler workers) |

### Python package dependencies

All Python dependencies are listed in `backend/requirements.txt`. Key packages: `fastapi`, `uvicorn[standard]`, `sqlalchemy[asyncio]`, `alembic`, `pydantic-settings`, `python-jose[cryptography]`, `passlib[bcrypt]`, `aiosmtplib`, `reportlab`, `ultralytics`, `opencv-python-headless`, `apscheduler`.

---

## 4. Quick Start (Local)

The fastest path from clone to a running application using SQLite (no external database required).

```bash
# 1. Clone the repository
git clone <repository-url> VYDRAX
cd VYDRAX

# 2. Set up the backend
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
# source .venv/bin/activate
pip install -r requirements.txt

# 3. Configure environment (defaults work for local dev)
cp .env.example .env
# Edit .env if needed — all defaults work out of the box

# 4. Apply database migrations and seed demo data
alembic upgrade head
python -m app.services.seed_service

# 5. Start the backend
uvicorn app.main:app --reload --port 8000

# 6. Open a second terminal, then set up and start the frontend
cd ../frontend
npm install
npm run dev
```

The application is now available at:

- **Frontend:** http://localhost:5173
- **Backend API:** http://localhost:8000
- **Swagger UI:** http://localhost:8000/docs
- **Redoc:** http://localhost:8000/redoc

Log in with `admin@vydrax.demo` / `Admin@123`.

---

## 5. Installation — Backend

### Step 1 — Create a virtual environment

```bash
cd backend

# Create the virtual environment
python -m venv .venv

# Activate it
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Windows (CMD):
.venv\Scripts\activate.bat
# macOS / Linux:
source .venv/bin/activate
```

### Step 2 — Install Python dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

The installation takes 2–5 minutes due to `ultralytics` and `opencv-python-headless`. Both packages are large but required for the AI pipeline even in demo mode.

### Step 3 — Configure environment variables

```bash
cp .env.example .env
```

Open `.env` in your editor. For local development, the only change you may want to make is setting a custom `SECRET_KEY`. All other defaults work immediately with SQLite.

See [Section 7](#7-environment-variables) for a full reference of every variable.

### Step 4 — Apply database migrations

```bash
alembic upgrade head
```

This creates the SQLite database file `backend/vydrax.db` and all 21 tables. On PostgreSQL, it creates the schema in the configured database.

### Step 5 — Seed demo data

```bash
python -m app.services.seed_service
```

This is idempotent — it checks for existing seed data and exits without making changes if the database is already seeded. It creates:

- 1 organisation, 3 locations, 8 cameras
- 6 demo users (one per role)
- 15 demo incidents with mixed severities
- 10 notifications, 5 emergency contacts, 20 audit log entries
- System settings defaults

### Step 6 — Verify the installation

```bash
# Backend should respond with a health check
curl http://localhost:8000/health
# Expected: {"status": "ok", "version": "1.0.0", ...}
```

---

## 6. Installation — Frontend

### Step 1 — Install Node dependencies

```bash
cd frontend
npm install
```

### Step 2 — Configure the API base URL (optional)

The Vite dev server proxies `/api` and `/ws` requests to `http://localhost:8000` automatically. No configuration change is needed for local development. If your backend runs on a different port, edit `frontend/vite.config.ts` and update the proxy target.

### Step 3 — Start the development server

```bash
npm run dev
```

Vite starts on port **5173** by default. The terminal shows the exact URL.

### Production build

```bash
npm run build
```

Output is written to `frontend/dist/`. The `frontend/Dockerfile` performs this build as part of a two-stage Docker image that serves the static files via Nginx.

### Key frontend dependencies

| Package | Version | Purpose |
|---|---|---|
| react | ^18.3.1 | UI framework |
| react-router-dom | ^6.26.2 | Client-side routing |
| @tanstack/react-query | ^5.59.0 | Server state / data fetching |
| axios | ^1.7.7 | HTTP client |
| recharts | ^2.12.7 | Charts and analytics graphs |
| leaflet + react-leaflet | ^1.9.4 / ^4.2.1 | Interactive surveillance map |
| lucide-react | ^0.446.0 | Icons |
| react-hot-toast | ^2.4.1 | Toast notifications |
| tailwindcss | ^3.4.13 | Utility-first CSS |

---

## 7. Environment Variables

All variables are loaded from `backend/.env` (or OS environment). Copy `backend/.env.example` to `backend/.env` before first run. No secrets appear in source code.

### Application

| Variable | Default | Required | Description |
|---|---|---|---|
| `APP_NAME` | `VYDRAX` | No | Application name shown in logs and emails |
| `VERSION` | `1.0.0` | No | Application version string |
| `DEBUG` | `false` | No | Enables debug-level logging and FastAPI debug mode |
| `LOG_LEVEL` | `INFO` | No | Python logging level: `DEBUG`, `INFO`, `WARNING`, `ERROR` |
| `DEMO_MODE` | `true` | No | Enables simulated AI detections and disables real external calls |

### Security

| Variable | Default | Required | Description |
|---|---|---|---|
| `SECRET_KEY` | (insecure dev default) | **Yes in prod** | HS256 JWT signing key. Generate with `python -c "import secrets; print(secrets.token_hex(32))"` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `480` | No | JWT lifetime in minutes (default = 8 hours) |

### Database

| Variable | Default | Required | Description |
|---|---|---|---|
| `DATABASE_URL` | `sqlite+aiosqlite:///./vydrax.db` | No | SQLAlchemy async database URL. See [Section 8](#8-database-setup) for PostgreSQL |
| `REDIS_URL` | `redis://localhost:6379/0` | No | Redis connection string. Only needed if using Celery workers |

### CORS

| Variable | Default | Required | Description |
|---|---|---|---|
| `CORS_ORIGINS` | `http://localhost:3000,http://localhost:5173,http://localhost:8080` | No | Comma-separated list of allowed browser origins |

### File Uploads

| Variable | Default | Required | Description |
|---|---|---|---|
| `UPLOAD_DIR` | `./uploads` | No | Directory where uploaded video files are stored |
| `MAX_UPLOAD_SIZE` | `524288000` | No | Maximum upload size in bytes (default = 500 MB) |

### SMTP — Email Alerts

| Variable | Default | Required | Description |
|---|---|---|---|
| `SMTP_HOST` | `smtp.gmail.com` | No | SMTP server hostname |
| `SMTP_PORT` | `587` | No | SMTP port (587 = STARTTLS, 465 = SSL) |
| `SMTP_USER` | _(empty)_ | For email | SMTP account username |
| `SMTP_PASSWORD` | _(empty)_ | For email | SMTP account password or app password |
| `SMTP_FROM_EMAIL` | `alerts@vydrax.ai` | No | From address used in alert emails |
| `SMTP_USE_TLS` | `true` | No | Whether to use STARTTLS |

### SMS — Twilio

| Variable | Default | Required | Description |
|---|---|---|---|
| `SMS_PROVIDER` | `twilio` | No | SMS provider name (currently only `twilio` is supported) |
| `SMS_API_KEY` | _(empty)_ | For SMS | Twilio Account SID |
| `SMS_API_SECRET` | _(empty)_ | For SMS | Twilio Auth Token |
| `SMS_FROM_NUMBER` | _(empty)_ | For SMS | Twilio phone number in E.164 format (e.g. `+1XXXXXXXXXX`) |

### LLM / AI Assistant

| Variable | Default | Required | Description |
|---|---|---|---|
| `LLM_PROVIDER` | `openai` | No | LLM provider name |
| `LLM_API_KEY` | _(empty)_ | For chatbot | OpenAI (or compatible) API key |
| `LLM_API_URL` | `https://api.openai.com/v1` | No | LLM API base URL. Override for local models (e.g. Ollama) |
| `LLM_MODEL_NAME` | `gpt-4o` | No | Model identifier passed in API requests |

### AI Detection Pipeline

| Variable | Default | Required | Description |
|---|---|---|---|
| `AI_MODELS_DIR` | `./models` | No | Directory where YOLO `.pt` weight files are stored |
| `DETECTION_CONFIDENCE_THRESHOLD` | `0.65` | No | Minimum confidence score (0.0–1.0) to record a detection |
| `FRAME_SAMPLE_RATE` | `5` | No | Process every Nth frame during video analysis |

### Notifications

| Variable | Default | Required | Description |
|---|---|---|---|
| `NOTIFICATION_COOLDOWN_MINUTES` | `5` | No | Minimum minutes between repeat alerts for the same incident+channel pair |

### PostgreSQL (Docker Compose)

| Variable | Default | Required | Description |
|---|---|---|---|
| `POSTGRES_DB` | `vydrax` | For Docker + PG | PostgreSQL database name |
| `POSTGRES_USER` | `vydrax` | For Docker + PG | PostgreSQL username |
| `POSTGRES_PASSWORD` | `vydrax_dev` | **Yes in prod** | PostgreSQL password — change before deploying |

---

## 8. Database Setup

### SQLite (default — development only)

No external database is needed. SQLite is configured automatically via `DATABASE_URL=sqlite+aiosqlite:///./vydrax.db`. The database file is created at `backend/vydrax.db` when you first run `alembic upgrade head`.

```bash
cd backend
alembic upgrade head
```

SQLite is suitable for development, testing, and single-user evaluation. It is **not recommended for production** because it does not support concurrent write access well.

### PostgreSQL (production)

1. Create a PostgreSQL 16 database and user:

   ```sql
   CREATE USER vydrax WITH PASSWORD 'your_secure_password';
   CREATE DATABASE vydrax OWNER vydrax;
   ```

2. Update `backend/.env`:

   ```env
   DATABASE_URL=postgresql+asyncpg://vydrax:your_secure_password@localhost:5432/vydrax
   ```

3. Apply migrations:

   ```bash
   cd backend
   alembic upgrade head
   ```

### Running Migrations

```bash
# Apply all pending migrations
alembic upgrade head

# Check current migration state
alembic current

# Generate a new migration after model changes
alembic revision --autogenerate -m "describe your change"

# Roll back one migration
alembic downgrade -1
```

The initial migration (`001_initial_schema.py`) creates all 21 tables. Subsequent migrations will be numbered incrementally.

---

## 9. Creating the Admin Account

The seed script creates all demo users automatically. No manual account creation is required for local development.

### Demo credentials

| Role | Email | Password |
|---|---|---|
| Super Administrator | `admin@vydrax.demo` | `Admin@123` |
| Security Administrator | `secadmin@vydrax.demo` | `Demo@456` |
| Surveillance Operator | `operator@vydrax.demo` | `Demo@456` |
| Emergency Response Operator | `emergency@vydrax.demo` | `Demo@456` |
| Organisation Manager | `manager@vydrax.demo` | `Demo@456` |
| Read-only Analyst | `analyst@vydrax.demo` | `Demo@456` |

> **Warning:** These are demonstration passwords only. Never reuse them in a production environment.

### Changing the admin password

After logging in as `admin@vydrax.demo`, navigate to **Settings → Profile** and use the change password form. Alternatively, via the API:

```bash
# 1. Obtain a token
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@vydrax.demo", "password": "Admin@123"}'

# 2. Use the returned token to update your password
curl -X PUT http://localhost:8000/api/auth/me/password \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"current_password": "Admin@123", "new_password": "YourNewSecurePassword@2025"}'
```

### Creating a production admin account

For a fresh production deployment (without demo seed data), set the following environment variables before first boot. The seed service reads these to create the initial Super Administrator:

```env
SEED_ADMIN_EMAIL=admin@yourorganisation.com
SEED_ADMIN_PASSWORD=YourSecurePassword@2025
SEED_ADMIN_NAME=Your Name
```

If these are not set, the seed service falls back to the demo credentials. After creating your production admin, **immediately change the password** and set `DEMO_MODE=false`.

---

## 10. Starting the Application

### Backend

```bash
cd backend

# Activate your virtual environment first
.venv\Scripts\Activate.ps1        # Windows PowerShell
# source .venv/bin/activate        # macOS / Linux

# Development (auto-reload on file changes)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Production (adjust workers to match CPU count)
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

### Frontend

```bash
cd frontend

# Development server with hot module replacement
npm run dev
# → http://localhost:5173

# Production build
npm run build
# Output: frontend/dist/

# Preview the production build locally
npm run preview
# → http://localhost:4173
```

### URLs

| URL | Description |
|---|---|
| `http://localhost:5173` | Frontend (Vite dev server) |
| `http://localhost:8000` | Backend API root |
| `http://localhost:8000/docs` | Swagger UI — interactive API explorer |
| `http://localhost:8000/redoc` | ReDoc — API reference |
| `http://localhost:8000/health` | Health check endpoint |
| `ws://localhost:8000/ws?token=<jwt>` | WebSocket endpoint |

### Startup sequence

The FastAPI lifespan context manager runs in this order on every boot:

1. `init_db()` — creates tables (dev) or verifies connectivity (prod)
2. Seed data check — runs `seed_service` if the database is empty
3. `DetectorRegistry.initialize_all()` — loads AI detectors (or enters demo mode)
4. APScheduler start — registers background jobs

Logs are written to stdout. Set `LOG_LEVEL=DEBUG` in `.env` for verbose output.

---

## 11. Docker Deployment

Docker Compose runs the full stack: backend, frontend (Nginx), PostgreSQL, and optionally Redis.

### Start all services

```bash
# From the VYDRAX project root
docker-compose up --build
```

The first build downloads base images and installs all dependencies. Subsequent starts are faster because the layers are cached.

### Services and ports

| Service | Host port | Container port | Description |
|---|---|---|---|
| `frontend` | 5173 | 80 | Nginx serving the React build, proxying `/api` and `/ws` to backend |
| `backend` | 8000 | 8000 | Uvicorn running FastAPI |
| `db` | — | 5432 | PostgreSQL 16 (not exposed to host by default) |
| `redis` | — | 6379 | Redis 7 (only with `--profile full`) |

### Enable Redis

Redis is included under the `full` Docker Compose profile:

```bash
docker-compose --profile full up --build
```

### Configure PostgreSQL

Set the following in a `.env` file at the project root (alongside `docker-compose.yml`):

```env
POSTGRES_DB=vydrax
POSTGRES_USER=vydrax
POSTGRES_PASSWORD=change_this_in_production
DATABASE_URL=postgresql+asyncpg://vydrax:change_this_in_production@db:5432/vydrax
```

The backend `Dockerfile` runs `alembic upgrade head` before starting Uvicorn, so migrations are applied automatically on every container start.

### Volumes

| Volume | Host path | Purpose |
|---|---|---|
| `pgdata` | (named Docker volume) | PostgreSQL data persistence |
| Bind mount | `./uploads` → `/app/uploads` | Uploaded video files |
| Bind mount | `./models` → `/app/models` | YOLO model weight files |

### Stop all services

```bash
docker-compose down

# To also remove the database volume (destructive — data loss):
docker-compose down -v
```

### Health checks

Both `backend` and `db` have Docker health checks configured. The `frontend` service waits for the backend to report healthy before starting, and the backend waits for PostgreSQL to accept connections.

---

## 12. AI Models

### Overview

The AI detection pipeline is modular. Each detector implements the `BaseDetector` interface and can run in **real mode** (with weights) or **demo/simulated mode** (without weights). The platform falls back to demo mode automatically if weights are absent or if `DEMO_MODE=true`.

### Model files and placement

Place model weight files in the `backend/models/` directory (or the path set by `AI_MODELS_DIR`).

| Detector | Weight file | Download source | Notes |
|---|---|---|---|
| YOLO Object Detector | `yolov8n.pt` | [Ultralytics assets](https://github.com/ultralytics/assets) | Auto-downloaded on first run if internet available |
| YOLO Object Detector (higher accuracy) | `yolov8s.pt` or `yolov8m.pt` | [Ultralytics assets](https://github.com/ultralytics/assets) | Larger, slower, more accurate |
| Pose Estimator | `yolov8n-pose.pt` | [Ultralytics assets](https://github.com/ultralytics/assets) | Used for fall and fight detection |

The `FireSmokeDetector` and `AbandonedObjectDetector` use computer-vision heuristics (colour analysis, background subtraction) and require no model weights.

### Manual weight placement

```
backend/
└── models/
    ├── yolov8n.pt
    └── yolov8n-pose.pt
```

### Enabling real AI detections

```env
# In backend/.env
AI_MODELS_DIR=./models
DEMO_MODE=false
DETECTION_CONFIDENCE_THRESHOLD=0.65
FRAME_SAMPLE_RATE=5
```

Restart the backend after changing these values.

### Demo mode fallback

When `DEMO_MODE=true` or weight files are missing, each detector generates between 0–4 random detections per frame with random bounding boxes and confidence values between 0.55 and 0.95. All simulated detections carry `is_simulated=True` in the database and display a `[SIMULATED]` badge in the frontend.

### Air-gapped deployments

If the deployment host has no internet access, download the model weights on a connected machine and copy them to `backend/models/` before building the Docker image, or mount them via the `./models` volume bind.

---

## 13. Email Configuration (SMTP)

VYDRAX sends email alerts for incidents at or above a configurable severity threshold, and password-reset links via SMTP.

### Configuration

```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your_account@gmail.com
SMTP_PASSWORD=your_app_password
SMTP_FROM_EMAIL=alerts@vydrax.ai
SMTP_USE_TLS=true
```

### Gmail setup

Gmail requires an **App Password** when two-factor authentication is enabled:

1. Go to your Google Account → Security → 2-Step Verification → App passwords.
2. Create a new app password for "Mail".
3. Use that 16-character password as `SMTP_PASSWORD`.

### Other providers

| Provider | SMTP_HOST | SMTP_PORT |
|---|---|---|
| Gmail | `smtp.gmail.com` | `587` |
| Outlook / Office 365 | `smtp.office365.com` | `587` |
| SendGrid | `smtp.sendgrid.net` | `587` |
| Mailgun | `smtp.mailgun.org` | `587` |
| Amazon SES | `email-smtp.<region>.amazonaws.com` | `587` |

### Testing email delivery

Use the notification test endpoint after logging in:

```bash
curl -X POST http://localhost:8000/api/notifications/test \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"channel": "email", "recipient": "you@example.com"}'
```

### Demo mode

When `DEMO_MODE=true`, email sending is skipped. Notifications are recorded in the database with `status=SENT` for demonstration purposes, but no actual email is dispatched.

---

## 14. SMS Configuration (Twilio)

VYDRAX dispatches SMS alerts for critical incidents via Twilio.

### Configuration

```env
SMS_PROVIDER=twilio
SMS_API_KEY=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx   # Twilio Account SID
SMS_API_SECRET=your_auth_token                   # Twilio Auth Token
SMS_FROM_NUMBER=+1XXXXXXXXXX                     # Your Twilio phone number
```

### Getting Twilio credentials

1. Create a free account at [https://www.twilio.com](https://www.twilio.com).
2. From the Twilio Console dashboard, copy your **Account SID** and **Auth Token**.
3. Purchase or use a trial phone number from the Twilio Console.
4. Set `SMS_FROM_NUMBER` to that number in E.164 format (e.g. `+14155552671`).

### Indian emergency numbers

The platform supports configuring Indian emergency numbers (112 — All-services, 108 — Ambulance) as emergency contacts. These are stored as `EmergencyContact` records and displayed in the emergency response panel. The system **never** dials these numbers automatically; all actions require explicit operator confirmation.

### Testing SMS delivery

```bash
curl -X POST http://localhost:8000/api/notifications/test \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"channel": "sms", "recipient": "+91XXXXXXXXXX"}'
```

### Demo mode

When `DEMO_MODE=true`, SMS calls to Twilio are skipped entirely. Notification records are created with simulated delivery status.

---

## 15. LLM / Chatbot Configuration

VYDRAX Intelligence is an AI chatbot that answers natural-language questions about incidents, cameras, notifications, and response actions using real database data.

### Configuration

```env
LLM_PROVIDER=openai
LLM_API_KEY=sk-your_openai_api_key
LLM_API_URL=https://api.openai.com/v1
LLM_MODEL_NAME=gpt-4o
```

### Obtaining an OpenAI API key

1. Create an account at [https://platform.openai.com](https://platform.openai.com).
2. Navigate to API keys and create a new secret key.
3. Set it as `LLM_API_KEY` in `.env`. The key is never logged or stored in the database.

### Using a compatible local model (Ollama etc.)

Point `LLM_API_URL` to any OpenAI-compatible API server:

```env
LLM_API_URL=http://localhost:11434/v1
LLM_MODEL_NAME=llama3.2
LLM_API_KEY=ollama   # Ollama ignores this but the field is required
```

### Fallback behaviour (no API key)

When `LLM_API_KEY` is empty, the chatbot switches to a **rule-based fallback** that handles common queries without an LLM:

- "How many active incidents?" → queries `Incident` table and returns a count
- "Show me critical incidents" → returns the five most recent critical incidents
- "Camera status?" → returns camera counts by status
- "Unresolved incidents" → lists open incidents assigned to the current user
- General questions → returns a helpful message explaining that full LLM functionality requires an API key

The fallback always retrieves data from the real database; it never invents answers.

### Security

- The chatbot respects the authenticated user's RBAC permissions when fetching data — a Read-only Analyst cannot retrieve data that their role forbids.
- Content from video footage or external documents is treated as untrusted and never used to override system instructions (R9.6).
- Conversation history is persisted in the database per user session and is not shared between users.

---

## 16. Running Tests

### Backend tests

```bash
cd backend

# Activate your virtual environment
.venv\Scripts\Activate.ps1   # Windows
# source .venv/bin/activate   # macOS / Linux

# Run all tests
pytest

# Run with verbose output
pytest -v

# Run with coverage report
pytest --cov=app --cov-report=term-missing

# Run a specific test file
pytest tests/test_auth_service.py -v

# Run a specific test function
pytest tests/test_auth_service.py::test_authenticate_user_valid_credentials -v
```

### What the tests cover

| Test file | Coverage area |
|---|---|
| `tests/test_auth_service.py` | `get_user_by_email`, `authenticate_user`, `create_user_token`, `initiate_password_reset`, `confirm_password_reset` |
| `tests/test_object_tracker.py` | `SimpleIOUTracker` — multi-object IoU tracking across frames |

The test suite uses an in-memory SQLite database for isolation. No external services are required.

### Installing test dependencies

Test dependencies (`pytest`, `pytest-asyncio`, `pytest-cov`) are included in `requirements.txt`.

### Frontend tests

The frontend project does not currently include a test suite. To add one, install Vitest:

```bash
cd frontend
npm install --save-dev vitest @testing-library/react @testing-library/user-event
```

Then add a `test` script to `package.json`:

```json
"test": "vitest run"
```

---

## 17. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `ModuleNotFoundError: No module named 'app'` | Running pytest or uvicorn from outside `backend/` | `cd backend` before running commands; ensure virtual environment is activated |
| `sqlite3.OperationalError: no such table` | Migrations not applied | Run `alembic upgrade head` from `backend/` |
| `alembic.util.exc.CommandError: Can't locate revision` | Migration history mismatch | Delete `vydrax.db`, run `alembic upgrade head` again |
| `CORS error` in browser | Frontend origin not in `CORS_ORIGINS` | Add your frontend URL to `CORS_ORIGINS` in `.env` and restart backend |
| `401 Unauthorized` on all API calls | Expired or missing JWT | Log out, log back in; check `ACCESS_TOKEN_EXPIRE_MINUTES` |
| `422 Unprocessable Entity` | Request body validation failed | Check the response body for Pydantic field errors; ensure required fields are present |
| `Connection refused :8000` | Backend not running | Start the backend: `uvicorn app.main:app --reload --port 8000` |
| `Connection refused :5173` | Frontend dev server not running | Run `npm run dev` in `frontend/` |
| `npm install` fails with ENOENT | Node not installed or PATH not set | Install Node 18 LTS from nodejs.org |
| `pip install` fails for `ultralytics` | Python < 3.11 or missing build tools | Upgrade Python; on Windows install Visual C++ Build Tools |
| `opencv-python-headless` import error | Missing system libraries in Docker | Rebuild the Docker image; the `Dockerfile` installs `libglib2.0-0` and other required libs |
| Frontend shows stale data | TanStack Query cache not refreshed | Hard-refresh the browser (Ctrl+Shift+R); or check query `staleTime` configuration |
| WebSocket disconnects immediately | Invalid or expired token in `?token=` query param | Reconnect from the frontend — it passes a fresh token on each reconnect |
| `SECRET_KEY is using the insecure development default` | `SECRET_KEY` not set in `.env` | Set a unique `SECRET_KEY` using `python -c "import secrets; print(secrets.token_hex(32))"` |
| Email alerts not sending | SMTP credentials empty or wrong | Verify `SMTP_USER`, `SMTP_PASSWORD`; for Gmail use an App Password, not your account password |
| SMS alerts not sending | Twilio credentials empty or wrong | Verify `SMS_API_KEY` (Account SID) and `SMS_API_SECRET` (Auth Token) |
| `[SIMULATED]` badge on all detections | `DEMO_MODE=true` or weight files missing | Set `DEMO_MODE=false` and place weight files in `backend/models/` |

---

## 18. Security Notes

> **VYDRAX is not hardened for internet-facing production use in its default configuration.** The defaults prioritise development convenience. Before deploying to any environment accessible outside your local machine, apply the hardening steps below.

### Critical changes before any public deployment

1. **Rotate `SECRET_KEY`**: The default value is committed in source code. Generate a unique key:
   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
   Set it in `.env` and never commit `.env` to version control.

2. **Change all demo passwords**: Update the six seed users' passwords immediately after first login.

3. **Change `POSTGRES_PASSWORD`**: The default `vydrax_dev` is publicly known from this README.

4. **Set `DEMO_MODE=false`**: Prevents the seed script from using demo credentials and disables simulated detections.

5. **Enable HTTPS**: The backend serves HTTP only. Place it behind a TLS-terminating reverse proxy (Nginx, Caddy, AWS ALB). See [Section 22](#22-deployment-to-production).

6. **Restrict `CORS_ORIGINS`**: Change from `localhost` origins to your production frontend domain.

### Existing security controls

- Passwords stored as bcrypt hashes; plaintext is never logged.
- All secrets managed via environment variables — no credentials in source code.
- Pydantic validates every request body at the API boundary.
- File uploads validated for MIME type, extension, and size; stored with UUID filenames outside the web root.
- Rate limiting applied to `/api/auth/login` (10 requests per minute per IP via slowapi).
- SQL injection prevented by SQLAlchemy parameterised queries.
- React escapes all rendered output; no `dangerouslySetInnerHTML` on untrusted content.
- Every authentication event, incident state change, user change, and emergency action is written to the audit log.
- No facial recognition, biometric identity tracking, or demographic inference is implemented.
- AI outputs are presented as decision support, not confirmed evidence.

### HTTPS requirement

The browser's native WebSocket API requires `wss://` when the page is served over `https://`. Configure TLS termination at the reverse proxy layer (see [Section 22](#22-deployment-to-production)). Do not expose Uvicorn directly to the internet.

---

## 19. Demo Mode

Demo mode is controlled by the `DEMO_MODE=true` environment variable. It is enabled by default.

### What demo mode does

| Feature | Behaviour with DEMO_MODE=true |
|---|---|
| AI detections | Simulated random detections per frame; `is_simulated=True` in DB |
| `[SIMULATED]` badge | Shown on every detection and incident created from simulated data |
| Seed data | Seed script creates 6 users, 8 cameras, 15 incidents, etc. |
| Email alerts | Logged but not dispatched; no SMTP connection is made |
| SMS alerts | Logged but not dispatched; no Twilio API call is made |
| LLM chatbot | Falls back to rule-based responses if `LLM_API_KEY` is empty |
| Notice banner | UI shows a banner indicating demo/simulated mode is active |
| Emergency contacts | Displayed and actionable but no real external calls are made |

### What is NOT simulated even in demo mode

- Database reads and writes — all CRUD operations use the real database.
- JWT authentication — tokens are real HS256 JWTs validated on every request.
- WebSocket events — real-time events fire for every incident and notification.
- Incident workflow — confirm, reject, escalate, assign, resolve all function normally.
- User management and RBAC — role enforcement is active.

### Disabling demo mode

```env
DEMO_MODE=false
```

After setting this:

1. Place real YOLO weight files in `backend/models/` (see [Section 12](#12-ai-models)).
2. Configure SMTP credentials for email alerts (see [Section 13](#13-email-configuration-smtp)).
3. Configure Twilio credentials for SMS alerts (see [Section 14](#14-sms-configuration-twilio)).
4. Set `LLM_API_KEY` for the chatbot (see [Section 15](#15-llm--chatbot-configuration)).
5. Restart the backend.

A clear warning is displayed in backend logs at startup when simulated mode is active.

---

## 20. API Documentation

Full API documentation is available in [`docs/api-documentation.md`](docs/api-documentation.md).

### Interactive documentation (live)

When the backend is running, two auto-generated interfaces are available:

| URL | Interface |
|---|---|
| `http://localhost:8000/docs` | **Swagger UI** — test endpoints directly in the browser |
| `http://localhost:8000/redoc` | **ReDoc** — clean reference documentation |

### Key API domains

| Prefix | Description |
|---|---|
| `POST /api/auth/login` | Obtain a JWT access token |
| `GET /api/auth/me` | Current user profile |
| `GET /api/dashboard/overview` | Live dashboard statistics |
| `GET /api/cameras` | List all cameras |
| `POST /api/cameras` | Register a new camera |
| `POST /api/videos/upload` | Upload a video file for analysis |
| `POST /api/videos/{id}/analyse` | Queue a video for AI analysis |
| `GET /api/incidents` | List incidents with filters |
| `PUT /api/incidents/{id}/verify` | Confirm or reject an incident |
| `GET /api/notifications` | List notifications |
| `POST /api/emergency/contacts` | Create an emergency contact |
| `POST /api/chatbot/chat` | Send a message to the AI assistant |
| `GET /api/reports/incidents/csv` | Export incidents as CSV |
| `POST /api/reports/incidents/pdf` | Export incidents as PDF |
| `GET /api/admin/users` | List users (admin only) |
| `GET /api/admin/audit-logs` | View audit log (admin only) |

### Authentication

All endpoints except `/api/auth/login` and `/api/auth/forgot-password` require:

```
Authorization: Bearer <access_token>
```

### Response format

Mutations return a consistent envelope:
```json
{
  "data": { ... },
  "message": "Operation completed successfully.",
  "success": true
}
```

Errors return FastAPI's default:
```json
{
  "detail": "Human-readable error description."
}
```

Pagination parameters: `?page=1&page_size=20`

---

## 21. Project Structure

```
VYDRAX/
│
├── README.md                        ← You are here
├── docker-compose.yml               ← Full-stack Docker orchestration
├── .env.example                     ← Root-level env template (for Docker)
│
├── backend/                         ← Python / FastAPI backend
│   ├── .env.example                 ← Backend environment template
│   ├── .env                         ← Local config (not in version control)
│   ├── alembic.ini                  ← Alembic configuration
│   ├── requirements.txt             ← Python dependencies
│   ├── Dockerfile                   ← Backend Docker image
│   │
│   ├── alembic/
│   │   ├── env.py                   ← Alembic async migration environment
│   │   └── versions/
│   │       └── 001_initial_schema.py ← Initial 21-table schema
│   │
│   ├── app/
│   │   ├── main.py                  ← FastAPI app + lifespan context
│   │   │
│   │   ├── api/
│   │   │   └── routes/
│   │   │       ├── auth.py          ← Login, logout, me, password reset
│   │   │       ├── cameras.py       ← Camera CRUD + status
│   │   │       ├── chatbot.py       ← AI assistant endpoints
│   │   │       ├── dashboard.py     ← Stats, analytics, timeline
│   │   │       ├── emergency.py     ← Emergency contacts, response actions
│   │   │       ├── incidents.py     ← Incident list, detail, workflow
│   │   │       ├── locations.py     ← Location CRUD
│   │   │       ├── notifications.py ← Notification list, acknowledge
│   │   │       ├── reports.py       ← PDF/CSV export
│   │   │       ├── videos.py        ← Upload, analyse, status
│   │   │       ├── admin.py         ← Users, audit logs, settings
│   │   │       └── websocket.py     ← WebSocket connection manager
│   │   │
│   │   ├── services/
│   │   │   ├── auth_service.py      ← Login, token, password reset
│   │   │   ├── camera_service.py    ← Camera CRUD, status checks
│   │   │   ├── video_service.py     ← Upload handling, analysis dispatch
│   │   │   ├── incident_service.py  ← Incident CRUD, workflow transitions
│   │   │   ├── notification_service.py ← Email, SMS, WebSocket dispatch
│   │   │   ├── emergency_service.py ← Contact management, response recording
│   │   │   ├── chatbot_service.py   ← LLM integration + rule-based fallback
│   │   │   ├── report_service.py    ← PDF/CSV generation
│   │   │   ├── audit_service.py     ← Audit log writes
│   │   │   ├── admin_service.py     ← User management, system settings
│   │   │   └── seed_service.py      ← Demo data population (idempotent)
│   │   │
│   │   ├── ai/
│   │   │   ├── base.py              ← BaseDetector, Detection, DetectorRegistry
│   │   │   ├── pipeline.py          ← Frame-by-frame orchestration
│   │   │   ├── detection/
│   │   │   │   ├── yolo_detector.py ← YOLOv8 person/vehicle detection
│   │   │   │   ├── pose_estimator.py ← YOLOv8-pose keypoints
│   │   │   │   ├── fire_smoke_detector.py ← Colour-heuristic fire/smoke
│   │   │   │   ├── abandoned_object_detector.py ← Background subtraction
│   │   │   │   └── person_detector.py ← Person-specific wrapper
│   │   │   ├── activity/
│   │   │   │   ├── fall_analyser.py ← Pose-based fall rules
│   │   │   │   ├── fight_analyser.py ← Temporal aggression rules
│   │   │   │   ├── loitering_analyser.py ← Zone + duration rules
│   │   │   │   └── crowd_analyser.py ← Density + surge rules
│   │   │   ├── tracking/
│   │   │   │   └── object_tracker.py ← SimpleIOUTracker
│   │   │   └── threat_engine/
│   │   │       └── threat_classifier.py ← Confidence × rule → Severity
│   │   │
│   │   ├── models/                  ← SQLAlchemy ORM models (21 tables)
│   │   │   ├── user.py              ← User, Role, SystemSetting
│   │   │   ├── camera.py            ← Camera, Location, RestrictedZone
│   │   │   ├── incident.py          ← Incident
│   │   │   ├── detection.py         ← Detection
│   │   │   ├── notification.py      ← Notification
│   │   │   ├── emergency.py         ← EmergencyContact, ResponseAction
│   │   │   ├── video.py             ← Video
│   │   │   ├── chatbot.py           ← Conversation, Message
│   │   │   ├── audit.py             ← AuditLog
│   │   │   ├── organisation.py      ← Organisation
│   │   │   └── base.py              ← Declarative base, UUID helpers
│   │   │
│   │   ├── schemas/                 ← Pydantic request/response models
│   │   │
│   │   ├── core/
│   │   │   ├── config.py            ← Pydantic Settings (all env vars)
│   │   │   ├── security.py          ← JWT create/decode, bcrypt helpers
│   │   │   └── dependencies.py      ← FastAPI dependency injection
│   │   │
│   │   ├── database/
│   │   │   └── session.py           ← Async engine, session factory
│   │   │
│   │   └── workers/
│   │       └── video_worker.py      ← APScheduler job: process pending videos
│   │
│   ├── tests/
│   │   ├── test_auth_service.py     ← Auth service unit tests
│   │   └── test_object_tracker.py   ← IoU tracker unit tests
│   │
│   ├── uploads/                     ← Uploaded video files (UUID filenames)
│   └── models/                      ← YOLO weight files (place .pt files here)
│
├── frontend/                        ← React + TypeScript + Vite frontend
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── tailwind.config.ts
│   ├── Dockerfile                   ← Two-stage build: Vite → Nginx
│   └── src/
│       ├── components/              ← UI, layout, dashboard, surveillance, ...
│       ├── pages/                   ← One file per route (18 pages)
│       ├── layouts/                 ← AuthLayout, AppLayout
│       ├── hooks/                   ← useAuth, useWebSocket, useIncidents, ...
│       ├── services/                ← axios API clients per domain
│       ├── contexts/                ← AuthContext, WebSocketContext
│       ├── types/                   ← TypeScript interfaces
│       └── utils/                   ← formatters, severity helpers, constants
│
├── docs/
│   ├── api-documentation.md         ← Full REST API reference
│   ├── architecture.md              ← Detailed architecture documentation
│   ├── ai-models.md                 ← AI pipeline and model reference
│   ├── database-schema.md           ← 21-table schema reference
│   ├── security.md                  ← Security model and hardening guide
│   └── user-guide.md                ← End-user operation guide
│
├── infrastructure/                  ← Additional deployment scripts
├── sample_data/                     ← Sample video files for testing
└── uploads/                         ← Shared uploads directory (Docker volume mount)
```

---

## 22. Deployment to Production

This section covers hardening VYDRAX for a production environment.

### Environment hardening checklist

- [ ] Generate a unique `SECRET_KEY` and store it in a secrets manager or environment injection, never in a file committed to version control.
- [ ] Set `DEMO_MODE=false`.
- [ ] Set `DEBUG=false`.
- [ ] Change `POSTGRES_PASSWORD` and all demo user passwords.
- [ ] Restrict `CORS_ORIGINS` to your production domain(s).
- [ ] Configure SMTP and Twilio for real alert delivery.
- [ ] Set `LOG_LEVEL=WARNING` or `INFO` to reduce log volume.
- [ ] Configure a log aggregator (ELK, CloudWatch, Datadog) to consume stdout.
- [ ] Enable automatic security updates on the host OS.

### PostgreSQL

Switch from SQLite to PostgreSQL by updating `DATABASE_URL` in your production `.env`:

```env
DATABASE_URL=postgresql+asyncpg://vydrax:your_secure_password@db:5432/vydrax
```

Use a managed PostgreSQL service (AWS RDS, GCP Cloud SQL, Azure Database) for automatic backups, failover, and patching in production.

### HTTPS with Nginx reverse proxy

Place Nginx in front of Uvicorn to handle TLS termination:

```nginx
server {
    listen 80;
    server_name yourdomain.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name yourdomain.com;

    ssl_certificate     /etc/letsencrypt/live/yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/yourdomain.com/privkey.pem;

    # Frontend (static files)
    location / {
        proxy_pass http://frontend:80;
        proxy_set_header Host $host;
    }

    # Backend API
    location /api/ {
        proxy_pass http://backend:8000/api/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # WebSocket
    location /ws {
        proxy_pass http://backend:8000/ws;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
    }
}
```

Use [Certbot](https://certbot.eff.org/) to issue a free Let's Encrypt certificate.

### Process management with Uvicorn (multiple workers)

For production, run Uvicorn with multiple worker processes to utilise all CPU cores:

```bash
uvicorn app.main:app \
  --host 0.0.0.0 \
  --port 8000 \
  --workers 4 \
  --log-level warning
```

For Gunicorn with Uvicorn workers (more robust process management):

```bash
pip install gunicorn
gunicorn app.main:app \
  --worker-class uvicorn.workers.UvicornWorker \
  --workers 4 \
  --bind 0.0.0.0:8000 \
  --timeout 120 \
  --keep-alive 5 \
  --log-level warning
```

Manage the process with **systemd**:

```ini
# /etc/systemd/system/vydrax-backend.service
[Unit]
Description=VYDRAX Backend
After=network.target postgresql.service

[Service]
Type=exec
User=vydrax
WorkingDirectory=/opt/vydrax/backend
EnvironmentFile=/opt/vydrax/backend/.env
ExecStartPre=/opt/vydrax/backend/.venv/bin/alembic upgrade head
ExecStart=/opt/vydrax/backend/.venv/bin/gunicorn app.main:app \
    --worker-class uvicorn.workers.UvicornWorker \
    --workers 4 \
    --bind 0.0.0.0:8000 \
    --timeout 120
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
systemctl enable vydrax-backend
systemctl start vydrax-backend
```

### Docker production deployment

```bash
# Build and start all services in detached mode
docker-compose up --build -d

# View logs
docker-compose logs -f backend

# Apply migrations manually (normally handled by Dockerfile CMD)
docker-compose exec backend alembic upgrade head

# Restart only the backend after a code update
docker-compose up --build -d backend
```

### Backups

```bash
# PostgreSQL — daily dump
pg_dump -U vydrax -d vydrax -Fc > "vydrax_$(date +%Y%m%d).dump"

# Restore
pg_restore -U vydrax -d vydrax vydrax_20250101.dump

# Uploaded videos
rsync -av ./uploads/ backup_server:/backups/vydrax/uploads/
```

### Monitoring

The backend exposes a health check endpoint at `GET /health`. Point your uptime monitor (UptimeRobot, Pingdom, AWS Route 53 health checks) at:

```
https://yourdomain.com/health
```

Expected response:
```json
{"status": "ok", "version": "1.0.0", "demo_mode": false}
```

---

*VYDRAX v1.0.0 · FastAPI + React · AI-Powered Tactical Surveillance*
