# Implementation Plan

## Overview

Build the complete VYDRAX full-stack AI surveillance platform. The backend uses Python/FastAPI/SQLAlchemy; the frontend uses React/TypeScript/Vite/Tailwind CSS. Tasks are grouped into 24 phases and must be executed in dependency order.

## Tasks

- [x] 1. Create backend/app/main.py — FastAPI app with lifespan (init_db + seed check), CORS middleware, exception handlers, all router includes, static file mount for uploads, and /health endpoint
- [x] 2. Create backend/app/api/__init__.py — master router aggregating all sub-routers with graceful try/except imports
- [x] 3. Configure Alembic: update backend/alembic/env.py for async SQLAlchemy; create backend/alembic.ini pointing to app.database.session
- [x] 4. Create backend/alembic/versions/001_initial_schema.py — explicit migration creating all 21 database tables from the existing models
- [x] 5. Create backend/app/services/seed_service.py — idempotent seeder: demo org, 3 locations, 8 cameras, 6 users (one per role), 15 incidents, 10 notifications, 5 emergency contacts, 10 system settings, 20 audit entries; all demo data marked is_demo=True
- [x] 6. Create backend/app/services/audit_service.py — log_action() helper and extract_request_meta() utility
- [x] 7. Create backend/.env.example and backend/.env — dev defaults with SQLite, no real credentials
  - Create backend/.env.example with all env var keys and placeholder values
  - Create backend/.env with working dev defaults (SQLite database URL, insecure dev secret key)
  - Never include real API keys, passwords, or secrets
- [x] 8. Create backend/app/schemas/auth.py — Pydantic models: LoginRequest, TokenResponse, UserMeResponse, PasswordResetRequest, PasswordResetConfirm
  - Depends on: 7
- [x] 9. Create backend/app/services/auth_service.py — authenticate_user(), create_user_token(), get_user_by_email(), initiate_password_reset(), confirm_password_reset()
  - Depends on: 8
- [x] 10. Create backend/app/api/routes/auth.py — POST /api/auth/login (OAuth2 form + JSON body), POST /api/auth/logout, GET /api/auth/me, POST /api/auth/forgot-password, POST /api/auth/reset-password; write audit log on login/logout
  - Depends on: 9
- [x] 11. Create backend/app/api/routes/websocket.py — ConnectionManager class and /ws WebSocket endpoint with JWT query-param auth; broadcast_event() and send_to_user() helpers; global manager instance imported by other services
  - Depends on: 7
- [x] 12. Create backend/app/schemas/dashboard.py — DashboardOverviewResponse, AnalyticsResponse, TimeSeriesPoint, SeverityCount, CategoryCount
  - Depends on: 7
- [x] 13. Create backend/app/api/routes/dashboard.py — GET /api/dashboard/overview (live camera/incident counts), GET /api/dashboard/analytics (incidents by severity/category last 30 days, response time stats, notification delivery rates)
  - Depends on: 12
- [x] 14. Create backend/app/schemas/camera.py — CameraCreate, CameraUpdate, CameraResponse, CameraListResponse, RestrictedZoneCreate, RestrictedZoneResponse, LocationCreate, LocationUpdate, LocationResponse
  - Depends on: 7
- [x] 15. Create backend/app/services/camera_service.py — full CRUD for cameras and locations; connect_camera() sets status ONLINE in demo mode; get_camera_stats()
  - Depends on: 14
- [x] 16. Create backend/app/api/routes/cameras.py — GET/POST /api/cameras, GET/PUT/DELETE /api/cameras/{id}, POST /api/cameras/{id}/connect, GET /api/cameras/{id}/status; RBAC operators and above
  - Depends on: 15
- [x] 17. Create backend/app/api/routes/locations.py — GET/POST /api/locations, GET/PUT/DELETE /api/locations/{id}, GET /api/locations/{id}/cameras
  - Depends on: 15
- [x] 18. Create backend/app/schemas/video.py — VideoUploadResponse, VideoStatusResponse, VideoAnalysisResult, VideoListResponse
  - Depends on: 7
- [x] 19. Create backend/app/services/video_service.py — save_upload() validates type/size/stores with UUID filename; get_video_status(); get_analysis_results(); list_videos()
  - Depends on: 18
- [x] 20. Create backend/app/api/routes/videos.py — POST /api/videos/upload (multipart), POST /api/videos/{id}/analyse, GET /api/videos/{id}/status, GET /api/videos, DELETE /api/videos/{id}
  - Depends on: 19
- [x] 21. Create backend/app/ai/activity/fall_analyser.py — FallAnalyser(BaseDetector): consumes pose detections, applies hip-to-shoulder ratio and floor-level posture rules; demo fallback with simulated events
  - Depends on: 7
- [x] 22. Create backend/app/ai/activity/fight_analyser.py — FightAnalyser(BaseDetector): tracks bounding-box overlap and velocity across frames; demo fallback
  - Depends on: 7
- [x] 23. Create backend/app/ai/activity/loitering_analyser.py — LoiteringAnalyser(BaseDetector): tracks person presence duration in configured zones; emits events when threshold exceeded
  - Depends on: 7
- [x] 24. Create backend/app/ai/activity/crowd_analyser.py — CrowdAnalyser(BaseDetector): tracks person count history; emits CROWD_DENSITY and CROWD_MOVEMENT events at configurable thresholds
  - Depends on: 7
- [x] 25. Create backend/app/ai/tracking/object_tracker.py — SimpleIOUTracker: assigns track IDs to detections across frames using IoU matching
  - Depends on: 7
- [x] 26. Create backend/app/ai/threat_engine/threat_classifier.py — ThreatClassifier: maps (detection_type, confidence, context) to (IncidentCategory, IncidentSeverity); deduplicates events within configurable time window
  - Depends on: 25
- [x] 27. Create backend/app/ai/pipeline.py — VideoPipeline: orchestrates frame sampling, all detectors and analysers, tracker, ThreatClassifier; persists Detection records and creates Incidents
  - Depends on: 21, 22, 23, 24, 25, 26
- [x] 28. Create backend/app/workers/video_worker.py — APScheduler job process_pending_videos() every 30 seconds; invokes VideoPipeline; updates Video status/progress; dispatches notifications on completion
  - Depends on: 27
- [x] 29. Create backend/app/schemas/incident.py — IncidentCreate, IncidentUpdate, IncidentResponse, IncidentDetailResponse, IncidentListResponse, IncidentNoteCreate, IncidentNoteResponse, ResponseActionCreate, ResponseActionResponse
  - Depends on: 7
- [x] 30. Create backend/app/services/incident_service.py — list_incidents() with filters, get_incident(), create_incident(), verify_incident(), assign_incident(), escalate_incident(), resolve_incident(), add_note(), add_response_action(); all mutations write audit logs and trigger WebSocket broadcast
  - Depends on: 29, 11
- [x] 31. Create backend/app/api/routes/incidents.py — GET /api/incidents (paginated/filtered), GET /api/incidents/{id}, POST /api/incidents, PUT /api/incidents/{id}, POST /api/incidents/{id}/verify, POST /api/incidents/{id}/assign, POST /api/incidents/{id}/escalate, POST /api/incidents/{id}/resolve, POST /api/incidents/{id}/notes
  - Depends on: 30
- [x] 32. Create backend/app/schemas/notification.py — NotificationResponse, NotificationListResponse, AcknowledgeRequest, UnreadCountResponse
  - Depends on: 7
- [x] 33. Create backend/app/services/notification_service.py — dispatch_dashboard_alert() (WebSocket + DB record), send_email_alert() (aiosmtplib), send_sms_alert() (Twilio HTTP), get_notifications(), acknowledge_notification(); cooldown prevents duplicates
  - Depends on: 32, 11
- [x] 34. Create backend/app/api/routes/notifications.py — GET /api/notifications (paginated), POST /api/notifications/{id}/acknowledge, POST /api/notifications/test, GET /api/notifications/unread-count
  - Depends on: 33
- [x] 35. Create backend/app/schemas/emergency.py — EmergencyContactCreate, EmergencyContactUpdate, EmergencyContactResponse, ResponseActionCreate, ResponseActionResponse
  - Depends on: 7
- [x] 36. Create backend/app/services/emergency_service.py — list_contacts(), create_contact(), update_contact(), delete_contact(), record_response_action() (requires confirmed flag; writes audit log)
  - Depends on: 35
- [x] 37. Create backend/app/api/routes/emergency.py — GET/POST /api/emergency/contacts, GET/PUT/DELETE /api/emergency/contacts/{id}, POST /api/emergency/actions (requires confirmed:true), GET /api/emergency/actions/{incident_id}
  - Depends on: 36
- [x] 38. Create backend/app/schemas/chatbot.py — ChatRequest, ChatResponse, ConversationResponse, ConversationListResponse, MessageResponse
  - Depends on: 7
- [x] 39. Create backend/app/services/chatbot_service.py — handle_message(): parse intent, fetch DB data respecting RBAC, call LLM API if configured else rule-based fallback, persist messages; never invent data not in DB
  - Depends on: 38
- [x] 40. Create backend/app/api/routes/chatbot.py — POST /api/assistant/chat, GET /api/assistant/conversations, GET /api/assistant/conversations/{id}, DELETE /api/assistant/conversations/{id}
  - Depends on: 39
- [x] 41. Create backend/app/services/report_service.py — generate_incident_csv(filters), generate_incident_pdf(incident_id) using ReportLab, generate_analytics_pdf(date_range)
  - Depends on: 29
- [x] 42. Create backend/app/api/routes/reports.py — GET /api/reports/incidents (?format=csv|pdf), GET /api/reports/{id}/pdf, GET /api/reports/analytics
  - Depends on: 41
- [x] 43. Create backend/app/services/admin_service.py — user CRUD with role assignment, system settings read/write, model registry listing, system health aggregation
  - Depends on: 7
- [x] 44. Create backend/app/api/routes/admin.py — GET/POST/PUT/DELETE /api/admin/users, GET/PUT /api/admin/settings, GET /api/admin/audit-logs, GET /api/admin/model-registry, GET /api/admin/system-health
  - Depends on: 43
- [x] 45. Create frontend/package.json, vite.config.ts, tsconfig.json, tailwind.config.ts, postcss.config.js, index.html, frontend/src/main.tsx, frontend/src/App.tsx with React Router and all page routes wired up
  - Depends on: 7
- [x] 46. Create frontend/src/index.css — Tailwind directives plus all CSS custom properties: dark navy/charcoal backgrounds, tactical green accent, red/amber/cyan severity colours, typography scale
  - Depends on: 45
- [x] 47. Create frontend/src/types/index.ts — TypeScript interfaces for all backend models: User, Role, Camera, Location, Incident, Detection, Notification, EmergencyContact, ChatMessage, AuditLog, DashboardOverview, AnalyticsData, Video, etc.
  - Depends on: 45
- [x] 48. Create frontend/src/services/api.ts — axios instance with VITE_API_URL base URL, JWT attach interceptor, 401 redirect interceptor
  - Depends on: 47
- [x] 49. Create frontend/src/contexts/AuthContext.tsx — AuthProvider with login(), logout(), user state, localStorage token persistence; useAuth() hook
  - Depends on: 48
- [x] 50. Create frontend/src/contexts/WebSocketContext.tsx — WebSocketProvider connecting to /ws?token=<jwt>; useWebSocket() hook with subscribe() and unsubscribe()
  - Depends on: 49
- [x] 51. Create all API service files: frontend/src/services/authApi.ts, camerasApi.ts, incidentsApi.ts, notificationsApi.ts, emergencyApi.ts, chatbotApi.ts, reportsApi.ts, adminApi.ts, dashboardApi.ts
  - Depends on: 48
- [x] 52. Create frontend/src/components/ui/ — Button, Input, Select, Textarea, Badge, Card, Modal, Table, Skeleton, Spinner, Toast; all styled with Tailwind dark-navy design tokens
  - Depends on: 46
- [x] 53. Create frontend/src/components/layout/ — Sidebar (collapsible, 17 nav items, role-based visibility), Topbar (notification bell, user menu, demo banner), AppLayout, AuthLayout
  - Depends on: 52, 50
- [x] 54. Create frontend/src/utils/severity.ts (colour mappings for severities/statuses) and frontend/src/utils/formatters.ts (timestamp, file size, duration formatters)
  - Depends on: 47
- [x] 55. Create frontend/src/pages/auth/LoginPage.tsx — email/password form, authApi.login(), token store, redirect to dashboard; VYDRAX branding, loading and error states
  - Depends on: 49, 52
- [x] 56. Create frontend/src/pages/auth/ForgotPasswordPage.tsx — email input, authApi.forgotPassword(), confirmation message
  - Depends on: 49, 52
- [x] 57. Create frontend/src/components/dashboard/ — StatsGrid.tsx (6 stat cards with WebSocket updates), ThreatChart.tsx (severity bar chart), CategoryChart.tsx (category pie chart), EventTimeline.tsx (live scrolling events), CameraStatusPanel.tsx (camera status grid)
  - Depends on: 52, 50
- [x] 58. Create frontend/src/pages/DashboardPage.tsx — assembles all dashboard components, fetches /api/dashboard/overview and /api/dashboard/analytics, subscribes to WebSocket events
  - Depends on: 57, 51
- [x] 59. Create frontend/src/pages/CameraManagementPage.tsx — camera table with status/location/type, Add/Edit/Delete modals with validation, connect/disconnect actions, restricted zone configuration
  - Depends on: 53, 51, 54
- [x] 60. Create frontend/src/pages/LiveSurveillancePage.tsx — camera grid cards, video upload panel (drag-and-drop + progress bar), HTML5 video playback, camera health indicators, demo stream placeholder
  - Depends on: 53, 51
- [x] 61. Create frontend/src/pages/AIDetectionCentrePage.tsx — detection configuration display, recent detections list (type/confidence/camera/timestamp), demo mode notice
  - Depends on: 53, 51
- [x] 62. Create frontend/src/components/incidents/ — IncidentTable.tsx (sortable with severity badges), IncidentFilters.tsx (multi-select filters persisted in URL params)
  - Depends on: 52, 54
- [x] 63. Create frontend/src/pages/ActiveIncidentsPage.tsx and IncidentHistoryPage.tsx — compose IncidentTable + IncidentFilters; Active shows unresolved only
  - Depends on: 62, 51
- [x] 64. Create frontend/src/pages/IncidentDetailPage.tsx — full incident detail: overview, evidence snapshot, detection explanation, severity/confidence display, verification workflow buttons, assign operator, notes timeline, alert delivery history, response actions; all actions call API and refresh via TanStack Query
  - Depends on: 62, 51
- [x] 65. Create frontend/src/pages/NotificationCentrePage.tsx — paginated notification list with channel icons, severity badges, status indicators, acknowledge buttons; real-time updates via WebSocket; unread count in Topbar
  - Depends on: 53, 51, 50
- [x] 66. Create frontend/src/pages/EmergencyResponsePage.tsx — emergency contacts CRUD table, active escalated incidents, emergency action panel with confirmation dialog, response action history
  - Depends on: 53, 51
- [x] 67. Create frontend/src/pages/ChatbotPage.tsx — split-pane layout: conversation list left, chat window right; message bubbles, send input, loading indicator, example queries, labelled VYDRAX Intelligence
  - Depends on: 53, 51
- [x] 68. Create frontend/src/pages/MonitoringMapPage.tsx — Leaflet map with camera markers (status colour-coded), incident markers (severity colour-coded), restricted zone polygons, click-to-sidebar detail, demo notice
  - Depends on: 53, 51
- [x] 69. Create frontend/src/pages/AnalyticsPage.tsx — Recharts: line chart (incidents over time), bar chart (severity), pie chart (categories), area chart (notification delivery rates), response time and resolution rate stat cards
  - Depends on: 57, 51
- [x] 70. Create frontend/src/pages/AfterActionReportsPage.tsx — resolved incidents list, AI-generated report draft, operator approval workflow, PDF export button
  - Depends on: 53, 51
- [x] 71. Create frontend/src/pages/UserManagementPage.tsx — user table with role badge, create/edit/deactivate modal, Super Administrator only
  - Depends on: 53, 51
- [x] 72. Create frontend/src/pages/OrganisationManagementPage.tsx — org profile form, location management (add/edit/delete)
  - Depends on: 53, 51
- [x] 73. Create frontend/src/pages/SystemSettingsPage.tsx — grouped settings form, masked SMTP/SMS values, model registry table
  - Depends on: 53, 51
- [x] 74. Create frontend/src/pages/AuditLogsPage.tsx — paginated audit log table with filters, read-only, admin only
  - Depends on: 53, 51
- [x] 75. Create frontend/src/pages/ThreatIntelligencePage.tsx — threat scoring explainer, risk summary cards, recent high-confidence detections, configurable thresholds display
  - Depends on: 53, 51
- [x] 76. Create docker-compose.yml at project root — backend, frontend, db (postgres:16), redis (profile:full); env_file, volumes, healthchecks, depends_on
  - Depends on: 44
- [x] 77. Create backend/Dockerfile — python:3.11-slim base, install requirements, copy app, run alembic upgrade head then uvicorn
  - Depends on: 44
- [x] 78. Create frontend/Dockerfile — node:20-alpine build stage (vite build), nginx:alpine serve stage
  - Depends on: 75
- [x] 79. Create infrastructure/scripts/setup.sh — create .env from .env.example, install deps, run migrations, seed data, print startup URLs
  - Depends on: 77, 78
- [x] 80. Create docs/architecture.md, docs/api-documentation.md, docs/ai-models.md, docs/database-schema.md, docs/security.md, docs/user-guide.md
  - Depends on: 44
- [x] 81. Create root README.md — all 22 documentation sections: what VYDRAX is, architecture, prerequisites, installation, env vars, database setup, admin creation, startup, Docker, AI models, email/SMS/LLM config, test execution, troubleshooting, security, deployment
  - Depends on: 80
- [x] 82. Create root .env.example with all variables and placeholder values only; create .gitignore
  - Depends on: 7
- [x] 83. Create sample_data/README.md explaining demo data, sample videos, and how to add test footage
  - Depends on: 5
- [x] 84. Create backend/tests/conftest.py — pytest fixtures: async test client, in-memory SQLite engine, DB session, seeded test users, auth tokens
  - Depends on: 10, 44
- [x] 85. Create backend/tests/test_auth.py — login success/failure, inactive user, token expiry, /me endpoint, logout audit log
  - Depends on: 84
- [x] 86. Create backend/tests/test_cameras.py — camera CRUD, status update, RBAC enforcement, location association
  - Depends on: 84, 16
- [x] 87. Create backend/tests/test_incidents.py — incident creation, list filtering, verify/reject/assign/resolve workflow, note addition, audit trail
  - Depends on: 84, 31
- [x] 88. Create backend/tests/test_notifications.py — notification creation, acknowledge, unread count, WebSocket broadcast mock
  - Depends on: 84, 34
- [x] 89. Create backend/tests/test_chatbot.py — rule-based fallback responses, DB-grounded answers, permission enforcement, message persistence
  - Depends on: 84, 40
- [x] 90. Create backend/tests/test_pipeline.py — AI pipeline with demo frames, simulated detections, incident creation from threat classifier, deduplication
  - Depends on: 84, 28
- [x] 91. Run backend server locally: verify startup, run Alembic migration, run seed, confirm /health and /api/auth/login return expected responses
  - Depends on: 84, 28, 44
- [x] 92. Install frontend dependencies (npm install) and run npm run build; verify build succeeds
  - Depends on: 75
- [x] 93. Run backend test suite (pytest backend/tests/ -v) and record results
  - Depends on: 85, 86, 87, 88, 89, 90
- [x] 94. Create PROJECT_TEST_REPORT.md — test results, implemented AI capabilities, capabilities requiring external weights/credentials, known limitations, demo mode behaviour
  - Depends on: 93
- [x] 95. Create VYDRAX_COMPLETE_PROJECT.zip via PowerShell Compress-Archive excluding node_modules/.venv/__pycache__/.git; verify archive opens and lists expected files
  - Depends on: 94

## Task Dependency Graph

```
1 → 2 → 3 → 4 → 5 → 6 → 7
7 → 8 → 9 → 10
7 → 11
7 → 12 → 13
7 → 14 → 15 → 16, 17
7 → 18 → 19 → 20
7 → 21, 22, 23, 24, 25 → 26 → 27 → 28
7 → 29 → 30 → 31
30, 11 → 33 → 34
7 → 32 → 33
7 → 35 → 36 → 37
7 → 38 → 39 → 40
29 → 41 → 42
7 → 43 → 44
7 → 45 → 46, 47
47 → 48 → 49 → 50, 51
46 → 52 → 53
47 → 54
49, 52 → 55, 56
52, 50 → 57 → 58
53, 51, 54 → 59, 60, 61, 62 → 63, 64
53, 51, 50 → 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75
44 → 76, 77, 80
75 → 78
77, 78 → 79
80 → 81
7 → 82
5 → 83
10, 44 → 84 → 85, 86, 87, 88, 89, 90, 91
75 → 92
85, 86, 87, 88, 89, 90 → 93 → 94 → 95
```

## Notes

- All backend tasks assume `d:\Project\VYDRAX\backend\` as the working root
- All frontend tasks assume `d:\Project\VYDRAX\frontend\` as the working root
- Demo credentials: admin@vydrax.demo / Admin@123 (Super Administrator)
- Tasks 1–6 are already complete
- Task 1.6 (audit_service.py) maps to task 6 in this plan and is complete
- The `~` marker in the original tasks.md means "queued" — all tasks from 7 onwards still need to be built
