# VYDRAX Platform — Architecture

## Overview

VYDRAX is a full-stack AI-powered tactical surveillance and human safety intelligence platform. It runs as three primary components: a Python/FastAPI backend, a React/TypeScript frontend, and a PostgreSQL (production) or SQLite (development) database. An optional Redis instance supports future Celery-based task queuing.

---

## Runtime Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Browser (React SPA)                          │
│  - React 18 + TypeScript + Vite + Tailwind CSS                      │
│  - REST calls via axios  │  Native WebSocket client                 │
└───────────────────────────────────┬─────────────────────────────────┘
                                    │ HTTP/WS  (port 5173 dev / 80 prod)
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     FastAPI (Uvicorn, port 8000)                    │
│                                                                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐              │
│  │  API Routers │  │  WebSocket   │  │  Static Files│              │
│  │  /api/*      │  │  Manager /ws │  │  /uploads/*  │              │
│  └──────┬───────┘  └──────┬───────┘  └──────────────┘              │
│         │                 │                                         │
│  ┌──────▼─────────────────▼──────────────────────────────────────┐  │
│  │                    Service Layer                               │  │
│  │  auth · camera · video · incident · notification              │  │
│  │  emergency · chatbot · report · admin · audit · seed          │  │
│  └──────┬─────────────────────────────────────────────────────┬──┘  │
│         │                                                     │     │
│  ┌──────▼──────────────────────────┐  ┌────────────────────────▼──┐  │
│  │       AI Detection Pipeline     │  │  Background Workers        │  │
│  │  YOLODetector (yolov8n.pt)      │  │  APScheduler               │  │
│  │  PoseEstimator (yolov8n-pose)   │  │  process_pending_videos()  │  │
│  │  FireSmokeDetector (heuristic)  │  │  alert_dispatcher()        │  │
│  │  AbandonedObjectDetector        │  └────────────────────────────┘  │
│  │  FallAnalyser                   │                                 │
│  │  FightAnalyser                  │                                 │
│  │  LoiteringAnalyser              │                                 │
│  │  CrowdAnalyser                  │                                 │
│  │  SimpleIOUTracker               │                                 │
│  │  ThreatClassifier               │                                 │
│  └──────┬──────────────────────────┘                                 │
│         │                                                           │
└─────────┼───────────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     Data Layer                                      │
│                                                                     │
│  SQLite (dev)   ──┐                                                 │
│  PostgreSQL 16  ──┴──▶  SQLAlchemy (async)  ──▶  Alembic migrations│
│                                                                     │
│  uploads/   (video files, stored with UUID filenames)               │
│  models/    (YOLO .pt weight files, optional)                       │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Component Descriptions

### FastAPI Backend (`backend/`)

**Entry point:** `backend/app/main.py`

The FastAPI application boots via a lifespan context manager that:
1. Runs `init_db()` to create tables (development) or verify connectivity.
2. Checks whether seed data exists; if not, runs `seed_service.py`.
3. Registers all AI detectors in `DetectorRegistry` and calls `initialize_all()`.
4. Starts the APScheduler background task scheduler.

All API routes are mounted under `/api`. Static file serving for uploads runs at `/uploads`. The WebSocket endpoint is at `/ws`.

**Key directories:**

| Path | Purpose |
|---|---|
| `app/api/routes/` | FastAPI route handlers (one file per domain) |
| `app/services/` | Business logic layer, database interactions |
| `app/models/` | SQLAlchemy ORM models (21 tables) |
| `app/schemas/` | Pydantic request/response models |
| `app/ai/` | Detection pipeline, analysers, threat engine |
| `app/core/` | Config, security (JWT/bcrypt), dependencies |
| `app/workers/` | APScheduler jobs |

### React Frontend (`frontend/`)

Built with Vite. Served by Nginx in production (`frontend/Dockerfile` two-stage build). In development, Vite's dev server proxies API requests to the backend.

All API calls go through a single axios instance (`src/services/api.ts`) that attaches the JWT from `localStorage` to every `Authorization: Bearer` header and redirects to `/login` on 401. Server state is managed by TanStack Query v5.

Real-time updates use a native WebSocket connection established by `WebSocketContext.tsx` after login. Components subscribe to event types (`incident_created`, `notification`, `camera_status`) without coupling directly to the socket.

### Database

SQLite is used for development (zero external dependencies). PostgreSQL 16 is used in production via Docker Compose.

Schema management is fully handled by Alembic. The migration file `001_initial_schema.py` creates all 21 tables. Run `alembic upgrade head` before starting the backend.

**Connection string examples:**

```
# Development (SQLite)
DATABASE_URL=sqlite+aiosqlite:///./vydrax.db

# Production (PostgreSQL)
DATABASE_URL=postgresql+asyncpg://vydrax:password@db:5432/vydrax
```

### WebSocket Manager

`app/api/routes/websocket.py` defines a `ConnectionManager` that holds active WebSocket connections keyed by `user_id`. After JWT validation on the query parameter `?token=<jwt>`, the socket is registered.

Other services broadcast events by importing the global `manager` instance:

```python
await manager.broadcast_event("incident_created", incident_dict)
await manager.send_to_user(user_id, "notification", payload)
```

### AI Detection Pipeline

Described fully in `docs/ai-models.md`. At a high level:

1. `VideoWorker` picks up videos with `processing_status = PENDING` every 30 seconds.
2. `VideoPipeline` samples frames at `FRAME_SAMPLE_RATE` (default: every 5th frame).
3. Each frame passes through all registered detectors in sequence.
4. Activity analysers consume those detections and emit higher-level events.
5. `ThreatClassifier` maps events to `IncidentCategory` + `IncidentSeverity`, deduplicates within a configurable window, and returns `ClassificationResult` objects.
6. The pipeline persists `Detection` records, creates `Incident` rows, and dispatches notifications.

### APScheduler Background Workers

Two jobs run continuously:

- **`process_pending_videos()`** — fires every 30 seconds; picks up `PENDING` videos and runs the full AI pipeline.
- **Alert dispatcher** — runs after each incident is created; triggers email (aiosmtplib), SMS (Twilio HTTP), and WebSocket notifications based on severity thresholds and cooldown windows.

---

## Data Flow: Video Processing

```
Operator uploads video file
        │
        ▼
POST /api/videos/upload
  → validate MIME type (video/mp4, video/avi, video/webm)
  → validate file size (≤ MAX_UPLOAD_SIZE, default 500 MB)
  → store as uploads/<uuid>.<ext>
  → create Video record (status=PENDING, progress=0)
  → return VideoUploadResponse
        │
        ▼
Operator triggers analysis (or auto-queue)
POST /api/videos/{id}/analyse
  → set processing_status=PROCESSING
        │
        ▼
APScheduler picks up job (every 30 s)
  → VideoPipeline.run(video_id)
       │
       ├─ Open video with OpenCV
       ├─ Sample every FRAME_SAMPLE_RATE-th frame
       ├─ For each frame:
       │    YOLODetector.detect(frame)         → person/vehicle bboxes
       │    PoseEstimator.detect(frame)         → keypoint arrays
       │    FireSmokeDetector.detect(frame)     → fire/smoke events
       │    AbandonedObjectDetector.detect(frame)
       │    FallAnalyser(pose_dets)
       │    FightAnalyser(person_dets, history)
       │    LoiteringAnalyser(person_dets, zones)
       │    CrowdAnalyser(count_history)
       │    ThreatClassifier.classify(all_events, camera_id)
       │      → deduplicate within 60 s window
       │      → return ClassificationResult[]
       │    persist Detection records
       │    create Incident records (if new threats found)
       │    dispatch Notifications
       │    update Video.processing_progress
       │
       └─ set processing_status=COMPLETED (or FAILED)
```

---

## Deployment Topology

### Development (local)

```
localhost:5173  →  Vite dev server (frontend)
                      │ proxy /api → localhost:8000
localhost:8000  →  Uvicorn (backend)
                      │ SQLite: ./vydrax.db
                      │ uploads/: ./uploads/
```

Start commands:
```bash
# Backend
cd backend
alembic upgrade head
python -m app.services.seed_service
uvicorn app.main:app --reload --port 8000

# Frontend
cd frontend
npm install
npm run dev
```

### Production (Docker Compose)

```
                   ┌────────────────────────────────────────────────┐
                   │  Docker Compose Network                        │
                   │                                                │
   :80 ──────────▶ │  nginx (frontend container)                   │
                   │       │ proxy /api, /ws → backend:8000        │
                   │       ▼                                        │
                   │  uvicorn (backend container, port 8000)        │
                   │       │                                        │
                   │       ▼                                        │
                   │  postgres:16 (db container)                    │
                   │  redis:7-alpine (redis container, profile:full)│
                   │                                                │
                   │  Volumes:                                      │
                   │    pgdata:/var/lib/postgresql/data             │
                   │    ./uploads:/app/uploads                      │
                   │    ./models:/app/models                        │
                   └────────────────────────────────────────────────┘
```

Start command:
```bash
docker-compose up --build
```

The backend `Dockerfile` runs `alembic upgrade head` before starting Uvicorn, ensuring migrations are applied on every container start.

---

## Configuration Summary

All configuration is loaded from environment variables (`.env` file) via Pydantic Settings. See `backend/app/core/config.py` for the full list of supported variables and their defaults. No secrets appear in source code.

Key variables:

| Variable | Default | Purpose |
|---|---|---|
| `SECRET_KEY` | (insecure dev default) | JWT signing key — **must be changed in production** |
| `DATABASE_URL` | SQLite | Database connection string |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `480` | Token lifetime (8 hours) |
| `DEMO_MODE` | `true` | Enables simulated AI detections |
| `MAX_UPLOAD_SIZE` | `524288000` | 500 MB upload cap |
| `DETECTION_CONFIDENCE_THRESHOLD` | `0.65` | Minimum confidence to record a detection |
| `FRAME_SAMPLE_RATE` | `5` | Process every Nth frame |
| `CORS_ORIGINS` | localhost:5173, etc. | Allowed browser origins |
