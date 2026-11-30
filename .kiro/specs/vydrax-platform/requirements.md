# VYDRAX Platform — Requirements

## Overview
VYDRAX is a full-stack AI-powered tactical surveillance and human safety intelligence platform. It enables authorised organisations to monitor live camera feeds, process uploaded video for AI-driven threat detection, manage incidents with a human-in-the-loop workflow, dispatch real-time alerts across multiple channels, coordinate emergency responses, and analyse incidents via an AI chatbot assistant. The platform must be genuinely functional with a persistent database, real API endpoints, working WebSocket notifications, and an operational frontend connected to the backend.

---

## R1 — Authentication & Access Control
- R1.1: Users authenticate via email/password and receive a signed JWT access token.
- R1.2: Tokens expire after a configurable period (default 8 hours).
- R1.3: Backend endpoints must validate JWT on every request and enforce RBAC.
- R1.4: Six roles exist: Super Administrator, Security Administrator, Surveillance Operator, Emergency Response Operator, Organisation Manager, Read-only Analyst.
- R1.5: Passwords are stored as bcrypt hashes; plaintext passwords are never logged or stored.
- R1.6: A first-run seed creates a default Super Administrator account using environment variables.
- R1.7: Forgot-password flow sends a reset link via configured SMTP.
- R1.8: Logout invalidates the client-side token; the backend records the logout in the audit log.

## R2 — Command Centre Dashboard
- R2.1: Dashboard returns live counts (total cameras, connected, offline, active incidents, critical incidents, pending verification, resolved).
- R2.2: Dashboard includes a live event timeline updated via WebSocket.
- R2.3: Charts show threat severity distribution, incident category breakdown, and camera status overview.
- R2.4: A monitoring map renders camera locations and active incident markers using real database coordinates.
- R2.5: All dashboard data originates from the backend database; no hardcoded static values are displayed as live data.

## R3 — Camera Management
- R3.1: Operators can create, read, update, and delete camera registrations.
- R3.2: Each camera has: name, description, type (IP/USB/RTSP/FILE), stream URL, location, resolution, FPS, status, and configuration JSON.
- R3.3: Camera status (ONLINE/OFFLINE/MAINTENANCE/ERROR) is tracked and displayed.
- R3.4: Cameras are grouped by location; locations are managed separately.
- R3.5: Restricted zones can be defined per camera with polygon coordinates and schedules.
- R3.6: The system does not claim a camera is ONLINE unless a real connection has been established or the camera is in demo mode.

## R4 — Video Processing
- R4.1: Operators can upload video files (MP4, AVI, WebM) up to the configured maximum size.
- R4.2: Uploaded videos are linked to a camera or standalone, and stored in the uploads directory.
- R4.3: Video analysis runs in a background worker (APScheduler or thread pool) and does not block the API.
- R4.4: Processing progress (0–100%) and status (PENDING/PROCESSING/COMPLETED/FAILED) are persisted and queryable.
- R4.5: Analysis results are stored in the Video record and linked to created Detection/Incident records.
- R4.6: Demo mode provides simulated analysis results without requiring real AI model weights.

## R5 — AI Detection Engine
- R5.1: The detection pipeline is modular; each detector implements the BaseDetector interface.
- R5.2: YOLO-based object detector handles person and vehicle detection with graceful fallback to simulated results when weights are unavailable.
- R5.3: Pose estimator uses YOLO-pose for fall/posture analysis; falls back to simulated keypoints.
- R5.4: Fire/smoke detector uses colour-heuristic analysis on video frames.
- R5.5: Abandoned object detector uses background subtraction and stationarity tracking.
- R5.6: Activity analysers (fall, fight, loitering, crowd anomaly, zone intrusion) operate on pose/detection outputs via configurable rule engines.
- R5.7: Every simulated detection is explicitly marked `is_simulated=True` and labelled as such in the UI.
- R5.8: Confidence thresholds, frame sample rate, and sensitivity are configurable via environment variables and system settings.
- R5.9: When model weights are unavailable, the system enters demo mode and displays a clear notice.

## R6 — Incident Management
- R6.1: Incidents are created automatically by the detection pipeline or manually by operators.
- R6.2: Each incident has: unique ID (VYDRAX-INC-XXXXXXXX), category, severity, title, description, camera, location, confidence, evidence snapshot, verification status, assigned operator, response history, and resolution notes.
- R6.3: Operators can confirm, reject (false positive), escalate, assign, add notes, and resolve incidents.
- R6.4: Every status change is recorded in the audit log.
- R6.5: Incident list supports filtering by severity, category, date range, verification status, camera, and location.
- R6.6: Incident detail page shows full timeline, evidence, detection explanation, alert delivery history, and response actions.
- R6.7: Incidents can be exported as CSV or PDF reports.

## R7 — Real-Time Alerts
- R7.1: Dashboard notifications are delivered via WebSocket to connected clients.
- R7.2: Email alerts are sent via configured SMTP for incidents at or above a configurable severity threshold.
- R7.3: SMS alerts are dispatched via Twilio (or configured provider) for critical incidents.
- R7.4: Alert cooldowns prevent duplicate notifications for the same incident within a configurable window.
- R7.5: Notification records track channel, status (QUEUED/SENT/DELIVERED/FAILED/ACKNOWLEDGED), and delivery timestamps.
- R7.6: Operators can acknowledge notifications from the notification centre.
- R7.7: The UI shows accurate delivery status; fabricated confirmations are not displayed.

## R8 — Emergency Response
- R8.1: Administrators configure emergency contacts (police, ambulance, fire, general emergency, organisation, caretaker) with phone, email, service type, and priority.
- R8.2: Indian emergency numbers (112, 108) are supported as configurable defaults.
- R8.3: When an incident is escalated, the emergency action panel displays relevant contacts and allows operators to record actions (call, SMS, mark contacted, escalate, resolve).
- R8.4: Every emergency action is recorded as a ResponseAction linked to the incident and operator.
- R8.5: The system does not automatically contact real emergency services; all actions require explicit operator confirmation.
- R8.6: Demo mode must not trigger real external communications.

## R9 — AI Chatbot (VYDRAX Intelligence)
- R9.1: The chatbot accepts natural-language questions from authorised operators.
- R9.2: It retrieves factual data from the database (incidents, cameras, notifications, response actions).
- R9.3: LLM integration uses a configurable API (OpenAI-compatible); API key provided via environment variable.
- R9.4: When no LLM API key is configured, a rule-based fallback handles common queries (incident summaries, camera status, unresolved incidents).
- R9.5: The chatbot respects the authenticated user's RBAC permissions when fetching data.
- R9.6: Content from video footage or external documents is treated as untrusted and never used to override system instructions.
- R9.7: Conversation history is persisted in the database per user session.
- R9.8: The chatbot does not invent incidents, camera data, or emergency actions not present in the database.

## R10 — Reporting & Analytics
- R10.1: The analytics page shows historical charts: incidents over time, detection accuracy trends, response time metrics, and notification delivery rates.
- R10.2: Incident reports can be exported as PDF (using ReportLab) or CSV.
- R10.3: After-action reports can be drafted by the AI assistant and approved by an operator.
- R10.4: Audit logs are viewable and filterable by administrators.

## R11 — Organisation & Administration
- R11.1: Organisation profile (name, address, logo, settings) is editable by Organisation Manager and above.
- R11.2: User management allows Super Administrator to create, edit, deactivate, and assign roles to users.
- R11.3: System settings (thresholds, notification preferences, retention policies) are configurable via the admin UI.
- R11.4: Model registry shows loaded AI models, their status, and configuration.

## R12 — Map & Location Intelligence
- R12.1: An interactive map (Leaflet/OpenStreetMap) displays camera locations with status indicators and active incident markers.
- R12.2: Map data uses actual coordinates from the database; demo locations are clearly labelled.
- R12.3: Restricted zones can be visualised on the map.
- R12.4: Sensitive location details are access-controlled.

## R13 — Security & Privacy
- R13.1: All API endpoints enforce HTTPS in production; development runs on HTTP with a clear warning.
- R13.2: Input validation is enforced by Pydantic on all API endpoints.
- R13.3: File uploads are validated for type and size; path traversal is prevented.
- R13.4: Rate limiting is applied to authentication endpoints.
- R13.5: No facial recognition, biometric identity tracking, or demographic inference is implemented.
- R13.6: AI outputs are presented as decision support, not confirmed evidence.
- R13.7: All secrets are managed via environment variables; no credentials appear in source code.
- R13.8: CORS is restricted to configured origins.

## R14 — Infrastructure & Packaging
- R14.1: The backend runs with `uvicorn` and is configurable via `.env`.
- R14.2: Alembic migrations manage all schema changes; `alembic upgrade head` initialises the schema.
- R14.3: A seed script populates demo data (organisations, locations, cameras, incidents, users).
- R14.4: Docker Compose configuration runs the full stack (backend, frontend, database, optional Redis).
- R14.5: A complete README documents installation, environment variables, model setup, and test execution.
- R14.6: A `VYDRAX_COMPLETE_PROJECT.zip` archive is created containing all source code, excluding `node_modules`, `.venv`, `__pycache__`, `.git`, and secrets.
- R14.7: Backend tests cover authentication, CRUD endpoints, incident workflow, and notification dispatch.
- R14.8: Frontend is built with React + TypeScript + Vite + Tailwind CSS and connects to the backend API.
