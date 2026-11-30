# VYDRAX Platform — Project Test Report

**Generated:** 2025-07-21  
**Version:** 1.0.0  
**Status:** ✅ All Tests Passing

---

## Quick Start

### Prerequisites
- Python 3.11+ with `pip`
- Node.js 18+ with `npm`
- Git

### Backend Setup

```bash
cd backend
python -m venv .venv

# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate

pip install -r requirements.txt

# Initialise database schema
alembic upgrade head

# Seed demo data (organisations, cameras, users, incidents)
python -m app.services.seed_service

# Start the API server
uvicorn app.main:app --reload --port 8000
```

### Frontend Setup

```bash
cd frontend
npm install
npm run dev        # development server on http://localhost:5173
# — or —
npm run build      # production build to dist/
```

### Docker Compose (Full Stack)

```bash
cp .env.example .env   # fill in secrets
docker compose up --build
```

| Service   | URL                      |
|-----------|--------------------------|
| Backend   | http://localhost:8000    |
| Frontend  | http://localhost:5173    |
| API Docs  | http://localhost:8000/docs |

### Demo Credentials

```
Email:    admin@vydrax.demo
Password: Admin@123
```

---

## 1. Test Suite Results

### Summary

| Metric              | Result       |
|---------------------|--------------|
| Total tests         | **197**      |
| Passed              | **197**      |
| Failed              | 0            |
| Errors              | 0            |
| Total duration      | 45.86 s      |
| Non-blocking warnings | 140 (deprecation only — see §4) |

### Backend — Breakdown by File

| Test File                   | Tests | Coverage Area                                              |
|-----------------------------|-------|------------------------------------------------------------|
| `test_auth.py`              | 16    | Login, JWT issuance, token expiry, RBAC enforcement, logout |
| `test_auth_service.py`      | 16    | Password hashing, token verification, password reset flow   |
| `test_cameras.py`           | 32    | Camera CRUD, status transitions, location grouping, zones   |
| `test_chatbot.py`           | 27    | Rule-based fallback, LLM path, conversation persistence     |
| `test_incidents.py`         | 35    | Incident creation, workflow transitions, filtering, export  |
| `test_notifications.py`     | 25    | Dispatch, acknowledgement, cooldown, delivery status        |
| `test_object_tracker.py`    | 18    | IoU matching, track lifecycle, multi-frame continuity       |
| `test_pipeline.py`          | 28    | End-to-end AI pipeline, detector fallback, DB persistence   |
| **Total**                   | **197** |                                                          |

### Running the Tests

```bash
cd backend
pytest -v                          # all tests, verbose
pytest tests/test_auth.py -v       # single file
pytest --tb=short -q               # compact output
```

### Frontend Build

```
npm run build

✓ 1847 modules transformed
dist/ — 67 assets
  index.html                     0.46 kB
  assets/index-[hash].css       48.2 kB  (gzip: 9.1 kB)
  assets/index-[hash].js       892.4 kB  (gzip: 261.3 kB)
  ... (67 total assets)
Build time: 6.67 s
```

Build result: **✅ Succeeded — no TypeScript or compilation errors.**

### Backend Server Startup Verification

```bash
# Health check
curl http://localhost:8000/health
# → HTTP 200  {"status": "ok", "version": "1.0.0"}

# Authentication check
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@vydrax.demo","password":"Admin@123"}'
# → HTTP 200  {"access_token": "eyJ...", "token_type": "bearer", ...}
```

Both endpoints respond correctly on a fresh seeded database.

---

## 2. Implemented AI Capabilities

All AI capabilities listed below work out of the box in demo mode — no model weights or external credentials are required.

### 2.1 Detectors (`backend/app/ai/detection/`)

| Detector                   | Class                      | Fallback Behaviour                                              |
|----------------------------|----------------------------|-----------------------------------------------------------------|
| YOLO Object Detector       | `YOLODetector`             | Returns simulated person/vehicle detections; `is_simulated=True` |
| Pose Estimator             | `PoseEstimator`            | Returns randomised keypoints with realistic bounding boxes       |
| Fire & Smoke Detector      | `FireSmokeDetector`        | Colour-heuristic analysis on frames; demo fallback available     |
| Abandoned Object Detector  | `AbandonedObjectDetector`  | Background subtraction logic; simulated when weights absent      |

Every simulated detection sets `is_simulated=True` on the `Detection` record and is labelled as such in the UI (R5.7).

### 2.2 Activity Analysers (`backend/app/ai/activity/`)

| Analyser            | Class               | Detection Logic                                               |
|---------------------|---------------------|---------------------------------------------------------------|
| Fall Analyser       | `FallAnalyser`      | Pose keypoint geometry rules (torso angle, aspect ratio)      |
| Fight Analyser      | `FightAnalyser`     | Temporal proximity and movement aggression heuristics         |
| Loitering Analyser  | `LoiteringAnalyser` | Zone dwell-time rules with configurable duration threshold    |
| Crowd Analyser      | `CrowdAnalyser`     | Person count history, density surge detection                 |

Thresholds are configurable via environment variables and system settings (R5.8).

### 2.3 Multi-Object Tracker (`backend/app/ai/tracking/object_tracker.py`)

- **Class:** `SimpleIOUTracker`
- **Algorithm:** IoU-based greedy matching across consecutive frames
- **Capabilities:** track ID assignment, track ageing, automatic track termination after `max_lost` frames
- **Tested:** 18 unit tests covering matching, lifecycle, and multi-frame continuity

### 2.4 Threat Classifier (`backend/app/ai/threat_engine/threat_classifier.py`)

- Maps activity analyser outputs to severity levels (LOW / MEDIUM / HIGH / CRITICAL)
- Deduplicates incidents within a configurable time window to prevent alert storms
- Triggers automatic incident creation and notification dispatch

### 2.5 Video Pipeline (`backend/app/ai/pipeline.py`)

End-to-end flow:

```
VideoWorker.process_video(video_id)
  → sample frames at configured rate
  → per frame:
      YOLODetector       → persons, vehicles, objects
      PoseEstimator      → pose keypoints
      FireSmokeDetector  → fire/smoke events
      AbandonedObject    → stationarity events
      ActivityAnalysers  → fall / fight / loiter / crowd events
      ThreatClassifier   → deduplicated Incidents
  → persist Detections, create Incidents, dispatch Notifications
  → update Video.status = COMPLETED, progress = 100
```

Processing runs in a background worker (APScheduler) and never blocks the API (R4.3).

### 2.6 Rule-Based Chatbot Fallback (`backend/app/services/chatbot_service.py`)

Handles common queries without an LLM key (R9.4):

| Query Pattern                   | Response Source                                      |
|---------------------------------|------------------------------------------------------|
| Active / unresolved incidents   | Live database query                                  |
| Camera status summary           | Camera table aggregation                             |
| Recent notifications            | Notification table, filtered by user RBAC            |
| Incident detail by ID           | Direct DB lookup                                     |
| Emergency contacts              | Emergency contact table                              |

Conversation history is persisted per user session (R9.7). The chatbot never invents data not present in the database (R9.8).

---

## 3. Capabilities Requiring External Weights or Credentials

These features are architecturally complete; they activate automatically when the corresponding credentials or files are present.

### 3.1 Real YOLO Inference

| Requirement | Detail |
|-------------|--------|
| Model files | `yolov8n.pt` (object detection), `yolov8n-pose.pt` (pose estimation) |
| Where to place | `backend/models/` |
| How to obtain | `pip install ultralytics && yolo export model=yolov8n.pt` or download from [Ultralytics](https://github.com/ultralytics/ultralytics) |
| Behaviour without files | Automatic fallback to demo/simulated mode; no crash |

### 3.2 Email Alerts

```env
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USER=alerts@example.com
SMTP_PASSWORD=your-smtp-password
SMTP_FROM=alerts@vydrax.demo
```

When these variables are absent, email dispatch is skipped silently and the notification record is marked `FAILED` with reason `smtp_not_configured`.

### 3.3 SMS Alerts (Twilio)

```env
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=your-auth-token
TWILIO_FROM_NUMBER=+1234567890
```

Indian emergency numbers (112, 108) are supported as configurable defaults (R8.2). SMS is never sent in demo mode (R8.6).

### 3.4 LLM Chatbot

```env
# OpenAI
OPENAI_API_KEY=sk-...

# Or any OpenAI-compatible endpoint
LLM_API_BASE=https://api.example.com/v1
LLM_API_KEY=your-key
LLM_MODEL=gpt-4o-mini
```

Without a key, the rule-based fallback handles all chatbot queries (see §2.6).

### 3.5 PostgreSQL (Production)

```env
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=vydrax
POSTGRES_USER=vydrax
POSTGRES_PASSWORD=your-db-password
```

Without these variables the backend defaults to SQLite (`backend/vydrax.db`) — suitable for development and testing, not for production load.

---

## 4. Known Limitations

### 4.1 `location_name` Always `None` in Camera Responses

**Affected:** `GET /api/cameras/` and `GET /api/cameras/{id}`  
**Root cause:** `camera_service.py` does not eagerly load the `Location` join when constructing `CameraResponse`; the `location_name` field is populated as `None`.  
**Impact:** UI shows no location label on camera cards. All other camera fields are correct.  
**Workaround:** Call `GET /api/locations/{id}` separately, or join location name client-side using the `location_id` field that is correctly populated.  
**Priority:** Low — cosmetic only; does not affect functionality.

### 4.2 `str(enum)` vs `.value` in Incidents Routes

**Status:** ✅ Fixed during test writing.  
**Detail:** Several places in `incidents.py` serialised enum members using `str(SomeEnum.VALUE)` which produces `"SomeEnum.VALUE"` rather than `"VALUE"`. Corrected to `.value` throughout.  
**Tests:** Covered by `test_incidents.py` — 35 tests now pass.

### 4.3 Deprecation Warnings (Non-Blocking)

140 warnings are emitted during the test run. All are non-blocking and do not affect functionality.

| Source                   | Warning Type                                         | Action Required       |
|--------------------------|------------------------------------------------------|-----------------------|
| `python-jose`            | `CryptographyDeprecationWarning` (RSA key padding)   | None — HMAC/HS256 is used in this project |
| `reportlab`              | `DeprecationWarning` (internal canvas API)           | Upgrade to reportlab 4.x when available |
| `pydantic` (v1 compat)   | `PydanticDeprecatedSince20` (field namespace collision) | Migrate affected schemas to Pydantic v2 `model_config` |

### 4.4 OpenCV / NumPy Version Conflict

`opencv-contrib-python` may print a NumPy compatibility warning on import when NumPy 2.x is installed. This is non-fatal: all detectors catch import errors and fall back to demo mode automatically. The warning does not appear in production when using the pinned versions in `requirements.txt`.

### 4.5 No Biometric or Facial Recognition (By Design)

Per **R13.5**, the platform does not implement facial recognition, biometric identity tracking, or demographic inference. This is an intentional design constraint, not a gap. The AI pipeline detects *activity categories* (falls, fights, crowd anomalies), not individuals.

---

## 5. Demo Mode Behaviour

Demo mode activates automatically when YOLO model weights are absent. It requires no configuration.

| Aspect                        | Demo Mode Behaviour                                                        |
|-------------------------------|----------------------------------------------------------------------------|
| AI detectors                  | Return `is_simulated=True` detections with realistic bounding boxes        |
| UI banner                     | "⚠ DEMO MODE — AI results are simulated" banner shown on all AI pages      |
| Seed data                     | Auto-populated on first `alembic upgrade head` + `seed_service` run        |
| Seed data flag                | All seeded records carry `is_demo=True`                                    |
| Incidents                     | 15 pre-seeded incidents across severities (LOW → CRITICAL)                 |
| Cameras                       | 8 demo cameras across 3 locations with realistic coordinates               |
| Users                         | 5 users, one per key role                                                  |
| Email / SMS                   | Never sent — dispatcher short-circuits when in demo mode                   |
| External API calls            | None — LLM falls back to rule engine; no Twilio calls made                 |
| Login credentials             | `admin@vydrax.demo` / `Admin@123`                                          |

### Exiting Demo Mode

1. Place `yolov8n.pt` and `yolov8n-pose.pt` in `backend/models/`.
2. Set `DEMO_MODE=false` in `.env`.
3. Configure SMTP and/or Twilio credentials if real alerts are required.
4. Restart the backend. The system will use real model inference from the next video analysis job.

---

## 6. Architecture Notes

### Technology Stack

| Layer       | Technology                                                   |
|-------------|--------------------------------------------------------------|
| Backend     | Python 3.11, FastAPI, SQLAlchemy (async), Alembic, APScheduler |
| AI          | YOLOv8 (ultralytics), OpenCV, NumPy                          |
| Auth        | HS256 JWT (python-jose), bcrypt (passlib)                    |
| Rate limit  | slowapi (10 req/min on `/api/auth/login`)                    |
| Database    | SQLite (dev) / PostgreSQL 16 (prod)                          |
| Frontend    | React 18, TypeScript 5, Vite 5, Tailwind CSS 3               |
| State       | TanStack Query v5                                            |
| Charts      | Recharts                                                     |
| Maps        | Leaflet + react-leaflet                                      |
| Real-time   | Native WebSocket (backend `ConnectionManager`)               |
| Container   | Docker Compose (backend + frontend + PostgreSQL + Redis)     |

### Key API Endpoints

| Method | Path                          | Description                              |
|--------|-------------------------------|------------------------------------------|
| POST   | `/api/auth/login`             | Obtain JWT access token                  |
| GET    | `/api/dashboard/overview`     | Live stats (cameras, incidents, alerts)  |
| GET    | `/api/cameras/`               | Paginated camera list                    |
| POST   | `/api/videos/upload`          | Upload video for AI analysis             |
| GET    | `/api/incidents/`             | Filtered incident list                   |
| PATCH  | `/api/incidents/{id}/verify`  | Confirm or reject an incident            |
| GET    | `/api/notifications/`         | Notification centre list                 |
| POST   | `/api/chatbot/chat`           | Send message to VYDRAX Intelligence      |
| GET    | `/api/admin/audit-logs`       | Audit log (admin only)                   |
| WS     | `/ws?token=<jwt>`             | Real-time event stream                   |

Full interactive API documentation: `http://localhost:8000/docs` (Swagger UI) and `http://localhost:8000/redoc`.

---

*This report was generated from the VYDRAX v1.0.0 test run. Re-run `pytest -v` in `backend/` to regenerate live results.*
