# VYDRAX Platform — User Guide

## Overview

VYDRAX is a tactical surveillance and human safety intelligence platform. This guide walks through every feature available to operators and administrators through the web interface.

---

## Getting Started

### Demo Credentials

The platform ships with pre-seeded demo accounts:

| Role | Email | Password |
|---|---|---|
| Super Administrator | admin@vydrax.demo | Admin@123 |
| Security Administrator | secadmin@vydrax.demo | Admin@123 |
| Surveillance Operator | operator@vydrax.demo | Operator@123 |
| Emergency Response Operator | emergency@vydrax.demo | Emergency@123 |
| Organisation Manager | orgmanager@vydrax.demo | Manager@123 |
| Read-only Analyst | analyst@vydrax.demo | Analyst@123 |

---

## Logging In

1. Open the VYDRAX web interface (default: `http://localhost:5173`).
2. Enter your email address and password.
3. Click **Sign In**.

On success, you are redirected to the **Command Centre Dashboard**. A JWT token is stored in your browser's `localStorage` and attached automatically to all subsequent requests.

If the login fails, check that your account is active and that you are using the correct credentials. After 10 failed attempts within one minute from your IP address, the system temporarily blocks further login attempts.

### Forgot Password

Click **Forgot your password?** on the login page. Enter your email address. If the address is registered, you will receive a reset email within a few minutes. The link is valid for one hour.

---

## Navigating the Interface

The left sidebar provides access to all platform sections. Items are shown or hidden based on your role.

| Sidebar Item | Description |
|---|---|
| Dashboard | Live operational overview |
| Live Surveillance | Camera grid and video upload |
| Camera Management | Register and configure cameras |
| AI Detection Centre | Detection configuration and recent detections |
| Threat Intelligence | Risk scores and detection confidence |
| Active Incidents | Unresolved incident list |
| Incident History | All incidents with full filter controls |
| Emergency Response | Emergency contacts and response actions |
| Notifications | Alert inbox |
| VYDRAX Intelligence | AI chatbot assistant |
| Monitoring Map | Interactive map of cameras and incidents |
| Analytics | Historical charts and metrics |
| After-Action Reports | Generate and approve post-incident reports |
| Organisation | Organisation profile and locations |
| User Management | Create and manage user accounts |
| System Settings | Configure thresholds, SMTP, SMS, AI |
| Audit Logs | Tamper-resistant operation history |

The **Topbar** shows:
- A notification bell with an unread count badge.
- Your username and role.
- A **Demo Mode** banner when simulated AI detections are active.

---

## Command Centre Dashboard

The dashboard is the default landing page. It refreshes automatically via WebSocket.

### Stats Grid
Six live counters:
- **Total Cameras** / **Online** / **Offline**
- **Active Incidents** / **Critical** / **Pending Verification**

These numbers update within seconds of any status change.

### Charts
- **Threat Severity Distribution** — bar chart showing incident counts by severity tier (last 30 days).
- **Incident Category Breakdown** — pie chart showing incident types.
- **Camera Status Overview** — camera status grid.

### Event Timeline
A scrolling list of recent events (incident created, camera status changed, notification sent). New events appear at the top in real time via WebSocket.

---

## Managing Cameras

Navigate to **Camera Management** from the sidebar.

### Registering a New Camera

1. Click **Add Camera**.
2. Fill in:
   - **Name** — descriptive name (e.g. "Main Entrance Camera").
   - **Camera Type** — IP, USB, RTSP, or FILE.
   - **Stream URL** — full RTSP or HTTP URL for IP cameras.
   - **Location** — select from the dropdown (locations are managed in Organisation).
   - **Resolution** and **FPS** (optional defaults: 1920×1080 @ 30 fps).
3. Click **Save**.

The camera is registered with status `OFFLINE`. Click **Connect** to attempt a connection. In demo mode, this sets the status to `ONLINE` immediately.

### Editing a Camera

Click the **pencil icon** next to a camera. You can update all fields. Resolution, FPS, and stream URL changes take effect on the next connection attempt.

### Deleting a Camera

Click the **trash icon**. This permanently deletes the camera and cascades to its detections and restricted zones. Incidents linked to the camera retain a `null` camera reference.

### Camera Status Indicators

| Status | Colour | Meaning |
|---|---|---|
| ONLINE | Green | Active and connected |
| OFFLINE | Grey | No connection |
| MAINTENANCE | Amber | Temporarily disabled |
| ERROR | Red | Connection or hardware fault |

### Configuring Restricted Zones

In a camera's detail view, navigate to the **Restricted Zones** tab. Click **Add Zone** and define:
- Zone name and type (RESTRICTED_ACCESS, PERIMETER, etc.).
- Polygon coordinates — click on the camera preview to place polygon vertices.
- Schedule — optionally restrict enforcement to specific hours.
- Severity — severity level for intrusion detections within this zone.

The zone is enforced by the AI pipeline's `LoiteringAnalyser` and `ThreatClassifier`.

---

## Uploading and Analysing Video

Navigate to **Live Surveillance**.

### Uploading a Video

1. Click **Upload Video** or drag and drop a file into the upload panel.
2. Supported formats: MP4, AVI, WebM. Maximum file size: 500 MB.
3. Optionally select an associated camera from the dropdown.
4. Click **Upload**.

A progress bar shows upload progress. Once complete, the video appears in the list with status **PENDING**.

### Starting Analysis

Click **Analyse** next to a pending video. The status changes to **PROCESSING**. The AI pipeline runs in the background every 30 seconds (the APScheduler interval).

### Monitoring Progress

The status panel updates automatically. The progress bar moves from 0% to 100% as frames are processed. When done, status changes to **COMPLETED** and a summary appears:
- Number of frames processed.
- Detections by type.
- Incidents created (linked to incident IDs).

If processing fails (e.g. unsupported codec), status changes to **FAILED** with an error message.

---

## Managing Incidents

Incidents are created automatically by the AI pipeline or manually by operators.

### Incident List

Navigate to **Active Incidents** for unresolved incidents, or **Incident History** for the full archive.

**Filtering options:**
- Severity (INFORMATIONAL / LOW / MEDIUM / HIGH / CRITICAL)
- Category (INTRUSION, VIOLENCE, FALL_DETECTED, etc.)
- Verification status (PENDING, CONFIRMED, FALSE_POSITIVE, UNDER_REVIEW)
- Camera / Location
- Date range

Filters are reflected in the URL so they can be bookmarked.

### Incident Detail Page

Click any incident row to open its detail page. The page shows:
- **Overview** — ID, category, severity, confidence, timestamps.
- **Evidence** — snapshot image and optional video clip.
- **Detection Explanation** — raw AI output including bounding box, detection type, confidence, and simulated flag.
- **Action Buttons** — workflow actions (see below).
- **Notes Timeline** — chronological operator notes.
- **Response Actions** — recorded emergency actions.
- **Alert Delivery History** — notification records for this incident.

### Verifying an Incident

Click **Verify**. Choose:
- **Confirm** — the incident is genuine. Changes `verification_status` to `CONFIRMED`.
- **False Positive** — dismiss the detection. Changes status to `FALSE_POSITIVE`.
- **Under Review** — flag for further review without committing a verdict.

Add an optional note explaining your assessment. The status change is recorded in the audit log.

### Assigning an Incident

Click **Assign**. Select an operator from the dropdown. Add optional assignment notes. The assigned operator sees the incident highlighted in their queue. All assignment history is preserved in the `incident_assignments` table.

### Escalating an Incident

Click **Escalate**. This raises the severity by one tier (e.g. HIGH → CRITICAL) and opens the emergency response panel. Add notes explaining why escalation is warranted. Escalation is recorded in the audit log and triggers additional notifications.

### Adding Notes

Click **Add Note** and type your observation. Notes are timestamped and attributed to your user account. They appear in the notes timeline in chronological order and cannot be edited or deleted after submission.

### Resolving an Incident

Click **Resolve**. Enter resolution notes describing the outcome (e.g. "Confirmed maintenance contractor — access was authorised"). The `resolved_at` timestamp is set. Resolved incidents move to Incident History.

### Creating an Incident Manually

From the incident list, click **Create Incident**. Fill in category, severity, title, description, and optionally a camera and location. Manual incidents carry no AI confidence score.

---

## Notifications

Navigate to **Notifications** to see all alerts.

Each notification shows:
- Channel icon (dashboard bell / email envelope / SMS phone).
- Severity badge.
- Linked incident ID and title.
- Delivery status (QUEUED / SENT / DELIVERED / FAILED / ACKNOWLEDGED).
- Timestamps.

Click **Acknowledge** to mark a notification as read. The notification bell badge count decrements accordingly.

New notifications appear at the top in real time via WebSocket without a page reload.

---

## Emergency Response

Navigate to **Emergency Response**.

### Managing Contacts

The contacts table lists all configured emergency services and personnel. Click **Add Contact** to register:
- Name and role.
- Phone and email.
- Service type: POLICE, AMBULANCE, FIRE, GENERAL_EMERGENCY, ORGANISATION, CARETAKER.
- Priority (1 = highest).

Indian emergency numbers (112 for police, 108 for ambulance) are supported as configurable defaults.

### Responding to an Escalated Incident

When an incident is escalated, the emergency action panel becomes active on the incident detail page. It shows relevant contacts sorted by priority and service type.

For each contact, available actions are:
- **Call** — log that you placed a phone call.
- **SMS** — log that you sent an SMS.
- **Mark Contacted** — confirm the contact has been reached.
- **Escalate** — flag for supervisor attention.
- **Resolve** — mark the emergency response as complete.

Each action requires a **confirmation dialog** before it is recorded. The platform does not automatically contact real emergency services. All actions are manually confirmed by the operator.

Recorded actions appear in the incident's Response Actions timeline.

---

## VYDRAX Intelligence (AI Chatbot)

Navigate to **VYDRAX Intelligence** from the sidebar.

### Starting a Conversation

Type a question in the input field and press Enter or click **Send**. The assistant responds with data retrieved from the live database.

**Example queries:**
- "How many critical incidents occurred today?"
- "Which cameras are currently offline?"
- "Show me unresolved incidents at Building A."
- "What was the resolution time for incident VYDRAX-INC-A1B2C3D4?"
- "Summarise all FALL_DETECTED incidents this week."

### How It Works

The assistant parses your intent, retrieves relevant data from the database (respecting your RBAC permissions), and either:
- **With LLM configured** — sends the data plus your query to the configured LLM API (OpenAI-compatible) and returns the model's response.
- **Without LLM** — uses a rule-based fallback that handles common query patterns with structured responses.

The chatbot never invents incidents, cameras, or statistics. All answers are grounded in the current database state.

### Conversation History

Past conversations appear in the left panel. Click any conversation to resume it. Delete a conversation by clicking the trash icon next to it.

---

## Monitoring Map

Navigate to **Monitoring Map**.

The map (powered by Leaflet and OpenStreetMap) shows:
- **Camera markers** — colour-coded by status (green = ONLINE, grey = OFFLINE, amber = MAINTENANCE, red = ERROR). Click a marker for the camera's detail card.
- **Incident markers** — colour-coded by severity (red = CRITICAL, orange = HIGH, yellow = MEDIUM, etc.). Click a marker for a compact incident summary.
- **Restricted zone polygons** — shown as coloured overlays on the map.

Demo locations are labelled with a `[DEMO]` tag.

---

## Analytics

Navigate to **Analytics** to view historical performance charts.

Charts available:
- **Incidents Over Time** — line chart showing daily incident count for the last 30 days.
- **Severity Distribution** — bar chart of incidents grouped by severity tier.
- **Category Breakdown** — pie chart of incident categories.
- **Notification Delivery Rates** — area chart showing the percentage of alerts successfully delivered by channel.
- **Response Time Statistics** — average minutes from incident creation to resolution.

---

## Generating Reports

### Incident Reports

Navigate to **Active Incidents** or **Incident History**. Apply filters for the date range, severity, or category you want. Click **Export**:
- **CSV** — downloads a spreadsheet with all filtered incidents.
- **PDF** — downloads a formatted PDF report.

### Single Incident PDF

Open any incident detail page and click **Download PDF** to export a full incident report including evidence details, notes, and response actions.

### After-Action Reports

Navigate to **After-Action Reports**. Select a resolved incident and click **Generate Draft**. The AI assistant produces a draft report covering the incident timeline, response taken, and recommendations. Review the draft and click **Approve** to finalise it.

---

## Organisation Management

Navigate to **Organisation** (requires Organisation Manager role or above).

Edit your organisation's:
- Name, description, address, city, state, country.
- Contact phone and email.
- Logo URL.

### Managing Locations

Under the Locations tab, add, edit, or delete physical sites. Each location has:
- Name, description, address.
- Latitude and longitude (used on the monitoring map).
- Location type (INDOOR, OUTDOOR, CAMPUS, etc.).

Deleting a location cascades to all cameras and restricted zones at that location.

---

## User Management

Navigate to **User Management** (Super Administrator only).

### Creating a User

Click **Add User**. Fill in:
- Email, username, full name.
- Password (must meet complexity requirements).
- Role — select from the six built-in roles.
- Organisation — assign to your organisation.

Click **Save**. The user can log in immediately.

### Editing a User

Click the **pencil icon** next to a user. You can update their name, role, or organisation. You cannot change another user's password directly; direct them to use the forgot-password flow.

### Deactivating a User

Click **Deactivate**. The user's account is soft-deleted: the `is_active` flag is set to `false`. Their historical records (audit logs, incident notes) are preserved. Deactivated users cannot log in and their tokens are invalidated at next expiry.

---

## System Settings

Navigate to **System Settings** (Super Administrator only).

Settings are grouped by category:

| Category | Key Settings |
|---|---|
| General | Demo mode, log level |
| Security | Token expiry, session timeout |
| AI Detection | Confidence threshold, frame sample rate, model directory |
| Notifications | Alert severity threshold, cooldown window |
| Email (SMTP) | Host, port, username, TLS enabled |
| SMS | Twilio API key and from number (masked) |
| LLM | Provider, API URL, model name, API key (masked) |

Sensitive values (API keys, passwords) are shown as `***` in the form. Enter a new value only when you want to change it; leaving `***` preserves the existing value.

---

## Audit Logs

Navigate to **Audit Logs** (Security Administrator and above).

The table shows all recorded security events. Filter by:
- User
- Action (LOGIN, INCIDENT_RESOLVED, USER_CREATED, etc.)
- Resource type (incident, camera, user, settings)
- Date range

Audit log entries cannot be modified or deleted through the UI. They represent a tamper-resistant record of platform activity.

---

## Troubleshooting

| Symptom | Likely Cause | Action |
|---|---|---|
| Login fails with valid credentials | Account deactivated | Contact your Super Administrator |
| Dashboard shows all zeros | Backend unreachable | Check that the backend is running on port 8000 |
| Notifications not received by email | SMTP not configured | Configure SMTP settings in System Settings |
| AI detections all say [SIMULATED] | Demo Mode is on | Set `DEMO_MODE=false` and install YOLO weights |
| Video analysis stuck at 0% | APScheduler not running | Restart the backend; check logs for scheduler errors |
| Map shows no markers | No location coordinates | Add latitude/longitude to locations in Organisation |
| Camera stuck at OFFLINE | No real connection / demo mode | Click Connect; in demo mode, status is set to ONLINE |
| Chatbot says "no data found" | Your role lacks permissions | Use an account with Operator role or above |
