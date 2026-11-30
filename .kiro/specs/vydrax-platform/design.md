# VYDRAX Platform — Design

## Architecture Overview

VYDRAX is a monorepo with three primary components:

```
VYDRAX/
├── backend/          # Python / FastAPI + SQLAlchemy + AI pipeline
├── frontend/         # React + TypeScript + Vite + Tailwind CSS
├── infrastructure/   # Docker Compose + setup scripts
└── docs/             # Architecture, API, security, user guide
```

### Runtime Architecture

```
Browser (React SPA)
    │  REST + WebSocket
    ▼
FastAPI (Uvicorn)
    ├── API Routers (auth, cameras, incidents, notifications, chatbot, ...)
    ├── WebSocket Manager (real-time events)
    ├── Service Layer (business logic)
    ├── AI Pipeline (detectors, activity analysers, threat engine)
    └── Background Workers (APScheduler — video processing, alert dispatch)
    │
    ▼
SQLite (dev) / PostgreSQL (prod) via SQLAlchemy async
    + uploads/ filesystem
    + optional Redis (Celery queue — not required for MVP)
```

---

## Backend Design

### Entry Point: `backend/app/main.py`
- Creates FastAPI app with CORS, exception handlers, and lifespan context.
- Lifespan: `init_db()` → seed data check → register detector registry → start APScheduler.
- Mounts all API routers under `/api`.
- Mounts static files for uploads.
- Registers WebSocket endpoint at `/ws`.

### Directory Structure (additions to existing skeleton)

```
backend/app/
├── main.py                     # FastAPI app + lifespan
├── api/
│   ├── __init__.py             # Router aggregator
│   └── routes/
│       ├── auth.py             # Login, logout, me, password reset
│       ├── dashboard.py        # Overview stats, analytics
│       ├── cameras.py          # Camera CRUD + connect
│       ├── locations.py        # Location CRUD
│       ├── videos.py           # Upload, analyse, status
│       ├── incidents.py        # List, detail, verify, assign, resolve
│       ├── notifications.py    # List, acknowledge, test
│       ├── emergency.py        # Contacts CRUD, response actions
│       ├── chatbot.py          # Chat, conversations
│       ├── reports.py          # PDF/CSV export
│       ├── admin.py            # Users, settings, audit logs
│       └── websocket.py        # WebSocket connection handler
├── services/
│   ├── auth_service.py         # Login, token, password reset
│   ├── camera_service.py       # Camera CRUD, status checks
│   ├── video_service.py        # Upload handling, analysis dispatch
│   ├── incident_service.py     # Incident CRUD, workflow transitions
│   ├── notification_service.py # Email, SMS, dashboard dispatch
│   ├── emergency_service.py    # Contact management, response recording
│   ├── chatbot_service.py      # LLM integration, fallback, DB retrieval
│   ├── report_service.py       # PDF/CSV generation
│   ├── audit_service.py        # Audit log writes
│   └── seed_service.py         # Demo data population
├── ai/
│   ├── base.py                 # EXISTS: BaseDetector, Detection, DetectorRegistry
│   ├── pipeline.py             # Orchestrates detectors per video frame
│   ├── detection/              # EXISTS: yolo, person, fire_smoke, abandoned, pose
│   ├── activity/
│   │   ├── fall_analyser.py    # Pose-based fall detection rules
│   │   ├── fight_analyser.py   # Temporal movement aggression rules
│   │   ├── loitering_analyser.py # Zone + duration rules
│   │   └── crowd_analyser.py   # Density + surge rules
│   ├── tracking/
│   │   └── object_tracker.py   # Simple IoU-based multi-object tracker
│   └── threat_engine/
│       └── threat_classifier.py # Confidence × rule → Severity + Incident creation
└── workers/
    └── video_worker.py         # APScheduler job: process pending videos
```

### API Design Conventions
- All routes return JSON with consistent envelope: `{"data": ..., "message": "...", "success": true}` for mutations; direct objects/lists for reads.
- Pagination via `?page=1&page_size=20` on list endpoints.
- Errors return `{"detail": "..."}` per FastAPI default.
- Authentication: `Authorization: Bearer <token>` header.
- Rate limiting: `slowapi` on auth endpoints (10 req/min per IP).

### WebSocket Design
- Single endpoint `/ws?token=<jwt>`.
- Server broadcasts JSON events: `{"type": "incident_created", "data": {...}}`, `{"type": "notification", "data": {...}}`, `{"type": "camera_status", "data": {...}}`.
- ConnectionManager holds active connections keyed by user_id.
- Background alert dispatcher sends events when incidents are created or notifications are queued.

### AI Pipeline Design
```
VideoWorker.process_video(video_id)
    → load frames at sample_rate (every N frames)
    → for each frame:
        detections = []
        detections += YOLODetector.detect(frame)         # persons, vehicles, objects
        detections += PoseEstimator.detect(frame)        # pose keypoints
        detections += FireSmokeDetector.detect(frame)    # fire/smoke
        detections += AbandonedObjectDetector.detect(frame)
        → ActivityAnalysers consume detections:
            FallAnalyser(pose_detections) → fall events
            FightAnalyser(person_detections, history) → fight events
            LoiteringAnalyser(person_detections, zones) → loitering events
            CrowdAnalyser(person_count_history) → crowd events
        → ThreatClassifier(all_events) → Incidents (deduped)
        → save Detections, create Incidents, dispatch Notifications
```

### Seed Data Strategy
`seed_service.py` creates (idempotent — skips if data exists):
- 1 Organisation: "VYDRAX Demo Operations"
- 3 Locations with real-ish coordinates
- 8 Demo cameras across locations
- 5 Users (one per key role)
- 15 Demo incidents (mix of severities and categories)
- 10 Notifications
- 5 Emergency contacts
- 20 Audit log entries
- SystemSettings defaults

---

## Frontend Design

### Technology Stack
- React 18 + TypeScript 5 + Vite 5
- Tailwind CSS 3 + custom design tokens (dark navy/charcoal/tactical green/red/amber/cyan)
- shadcn/ui components (adapted for dark theme)
- React Router v6 (nested layouts)
- TanStack Query v5 (server state)
- Recharts (charts)
- Leaflet + react-leaflet (maps)
- Socket.IO client / native WebSocket (real-time)
- Lucide React (icons)
- react-hot-toast (notifications)
- axios (HTTP client)

### Design System Tokens
```css
--color-bg-primary: #0a0d14      /* deep navy */
--color-bg-secondary: #0f1520    /* panel navy */
--color-bg-tertiary: #161d2e     /* card bg */
--color-border: #1e2a40          /* subtle border */
--color-accent-green: #00ff9d    /* tactical green */
--color-accent-red: #ff3b3b      /* critical */
--color-accent-amber: #ffb300    /* warning */
--color-accent-cyan: #00d4ff     /* informational */
--color-text-primary: #e8eaf0    /* primary text */
--color-text-secondary: #7a8499  /* muted text */
```

### Page Structure

```
src/
├── components/
│   ├── ui/              # Button, Input, Badge, Card, Modal, Table, Skeleton, Toast
│   ├── layout/          # AppShell, Sidebar, Topbar, BreadcrumbNav
│   ├── dashboard/       # StatsGrid, EventTimeline, ThreatChart, CameraStatusPanel
│   ├── surveillance/    # CameraCard, VideoUploadPanel, StreamViewer, VideoPlayer
│   ├── incidents/       # IncidentTable, IncidentDetail, IncidentFilters, WorkflowActions
│   ├── alerts/          # NotificationPanel, AlertBanner, AlertHistory
│   ├── emergency/       # EmergencyPanel, ContactCard, ResponseActionForm
│   ├── chatbot/         # ChatWindow, MessageBubble, ConversationList
│   ├── maps/            # SurveillanceMap, CameraMarker, IncidentMarker
│   ├── admin/           # UserTable, RoleEditor, SystemSettingsForm
│   ├── reports/         # ReportBuilder, ExportButtons
│   └── notifications/   # NotificationCentre, NotificationItem
├── pages/
│   ├── auth/            # LoginPage, ForgotPasswordPage
│   ├── DashboardPage
│   ├── LiveSurveillancePage
│   ├── CameraManagementPage
│   ├── AIDetectionCentrePage
│   ├── ThreatIntelligencePage
│   ├── ActiveIncidentsPage
│   ├── IncidentHistoryPage
│   ├── IncidentDetailPage
│   ├── EmergencyResponsePage
│   ├── NotificationCentrePage
│   ├── ChatbotPage
│   ├── MonitoringMapPage
│   ├── AnalyticsPage
│   ├── AfterActionReportsPage
│   ├── OrganisationManagementPage
│   ├── UserManagementPage
│   ├── SystemSettingsPage
│   └── AuditLogsPage
├── layouts/
│   ├── AuthLayout.tsx
│   └── AppLayout.tsx
├── hooks/
│   ├── useAuth.ts
│   ├── useWebSocket.ts
│   ├── useIncidents.ts
│   ├── useCameras.ts
│   └── useNotifications.ts
├── services/
│   ├── api.ts           # axios instance with interceptors
│   ├── authApi.ts
│   ├── camerasApi.ts
│   ├── incidentsApi.ts
│   ├── notificationsApi.ts
│   ├── chatbotApi.ts
│   └── reportsApi.ts
├── contexts/
│   ├── AuthContext.tsx
│   └── WebSocketContext.tsx
├── types/
│   └── index.ts         # All TypeScript interfaces matching backend schemas
└── utils/
    ├── formatters.ts
    ├── severity.ts
    └── constants.ts
```

### Routing Structure
```
/login                    → LoginPage (public)
/forgot-password          → ForgotPasswordPage (public)
/                         → AppLayout (protected)
  /dashboard              → DashboardPage
  /surveillance           → LiveSurveillancePage
  /cameras                → CameraManagementPage
  /detection              → AIDetectionCentrePage
  /threats                → ThreatIntelligencePage
  /incidents              → ActiveIncidentsPage
  /incidents/:id          → IncidentDetailPage
  /history                → IncidentHistoryPage
  /emergency              → EmergencyResponsePage
  /notifications          → NotificationCentrePage
  /chatbot                → ChatbotPage
  /map                    → MonitoringMapPage
  /analytics              → AnalyticsPage
  /after-action           → AfterActionReportsPage
  /organisation           → OrganisationManagementPage
  /users                  → UserManagementPage
  /settings               → SystemSettingsPage
  /audit                  → AuditLogsPage
```

---

## Database Migration Strategy

- Alembic configured for async SQLAlchemy.
- Single initial migration creates all tables.
- `alembic upgrade head` is run before starting the backend.
- Seed data is applied after migration via `python -m app.services.seed_service`.

---

## Infrastructure Design

### Docker Compose
```yaml
services:
  backend:
    build: ./backend
    ports: ["8000:8000"]
    env_file: .env
    volumes: [./uploads:/app/uploads, ./models:/app/models]
    depends_on: [db]
  frontend:
    build: ./frontend
    ports: ["5173:80"]
    depends_on: [backend]
  db:
    image: postgres:16
    environment: [POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD]
    volumes: [pgdata:/var/lib/postgresql/data]
  redis:
    image: redis:7-alpine
    profiles: [full]
volumes:
  pgdata:
```

### Environment Variables (`.env.example`)
All sensitive values as placeholders; no real credentials.

---

## Security Design

- Passwords: bcrypt via passlib.
- Tokens: HS256 JWT with configurable secret and expiry.
- File uploads: MIME-type validation, extension whitelist, size cap, stored outside web root with UUID filenames.
- CORS: restricted to `CORS_ORIGINS` list.
- Rate limiting: slowapi on `/api/auth/login` (10/min per IP).
- SQL injection: prevented by SQLAlchemy parameterised queries.
- XSS: React escapes output by default; no `dangerouslySetInnerHTML` on untrusted content.
- Audit log: every authentication event, incident state change, user change, and emergency action.
