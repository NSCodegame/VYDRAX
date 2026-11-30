# VYDRAX — Sample Data & Demo Seed Guide

This directory holds test footage placeholders and documents everything the seed service loads into a fresh database. It is safe to commit; the `videos/` subdirectory contains only a `.gitkeep` and no actual media.

---

## 1. What Gets Seeded

The seed runs automatically at first startup (or via `python -m app.services.seed_service`). It is **idempotent** — if any roles already exist in the database the seeder exits immediately without touching other tables.

| Entity | Count | Notes |
|---|---|---|
| Organisation | 1 | "VYDRAX Demo Operations", Mumbai, India |
| Locations | 3 | Main Security Operations Centre · North Perimeter · Parking Structure Alpha |
| Cameras | 8 | Mix of IP, RTSP, and FILE types; statuses ONLINE/OFFLINE/MAINTENANCE |
| Roles | 6 | Super Administrator through Read-only Analyst (all `is_system=True`) |
| Users | 6 | One per role; passwords bcrypt-hashed at seed time |
| Incidents | 15 | Spread across last 30 days; every severity and category represented |
| Notifications | 10 | Linked to first 10 incidents; all channels and statuses sampled |
| Emergency Contacts | 5 | Police (100), Ambulance (108), Fire (101), National (112), On-site Security |
| System Settings | 10 | Detection thresholds, alert toggles, retention policies, UI flags |
| Audit Log Entries | 20 | LOGIN, CREATE, UPDATE, DELETE actions across users/cameras/incidents |

All seeded records carry `is_demo=True` where the model supports it so the UI can display the demo-mode banner.

### Locations detail

| # | Name | Lat/Lon | Type |
|---|---|---|---|
| 0 | Main Security Operations Centre | 19.0760, 72.8777 | OPERATIONS_CENTRE |
| 1 | North Perimeter | 19.0820, 72.8820 | PERIMETER |
| 2 | Parking Structure Alpha | 19.0740, 72.8750 | PARKING |

### Camera detail

| Name | Location | Type | Status |
|---|---|---|---|
| Entrance Gate 1 | Main SOC | IP | ONLINE |
| Server Room | Main SOC | IP | ONLINE |
| Lobby East | Main SOC | RTSP | ONLINE |
| Perimeter Fence North-01 | North Perimeter | IP | ONLINE |
| Perimeter Fence North-02 | North Perimeter | IP | OFFLINE |
| Guard Post Alpha | North Perimeter | RTSP | MAINTENANCE |
| Parking Level 1 — Entry | Parking Alpha | IP | ONLINE |
| Parking Level 2 — Overview | Parking Alpha | FILE | OFFLINE |

### Incident pool (15 entries)

Categories cycled: INTRUSION · FALL_DETECTED · FIRE_SMOKE · VIOLENCE · LOITERING · CROWD_ANOMALY · SUSPICIOUS_OBJECT · UNAUTHORIZED_ACCESS · PERIMETER_BREACH

Severities cycled: CRITICAL · HIGH · MEDIUM · LOW

Verification statuses cycled: CONFIRMED · PENDING · FALSE_POSITIVE · UNDER_REVIEW

### Emergency contacts

| Name | Phone | Type |
|---|---|---|
| Mumbai Police Control Room | 100 | POLICE |
| Ambulance Service | 108 | AMBULANCE |
| Fire Brigade Control | 101 | FIRE |
| National Emergency Helpline | 112 | GENERAL_EMERGENCY |
| On-site Security Manager | +91-22-4000-0101 | ORGANISATION |

### System settings seeded

| Key | Default Value |
|---|---|
| `detection.confidence_threshold` | `0.65` |
| `detection.frame_sample_rate` | `5` |
| `alert.email_enabled` | `true` |
| `alert.sms_enabled` | `false` |
| `alert.dashboard_enabled` | `true` |
| `alert.cooldown_minutes` | `15` |
| `retention.incident_days` | `90` |
| `retention.detection_days` | `30` |
| `ui.demo_mode` | `true` |
| `ui.organisation_name` | `VYDRAX Demo Operations` |

---

## 2. Demo User Credentials

> **These are demo passwords only.** Never reuse them in a staging or production environment.

| Email | Password | Role | What they can access |
|---|---|---|---|
| `admin@vydrax.demo` | `Admin@123` | Super Administrator | Full unrestricted access — users, roles, orgs, cameras, incidents, settings, audit logs, AI models |
| `secadmin@vydrax.demo` | `Demo@456` | Security Administrator | User management, camera config, incidents, notifications, emergency contacts, system settings |
| `operator@vydrax.demo` | `Demo@456` | Surveillance Operator | Camera read, incident triage (create/update), notifications read/update, reports read |
| `emergency@vydrax.demo` | `Demo@456` | Emergency Response Operator | Incident read/update, emergency contacts read, notifications, cameras read |
| `manager@vydrax.demo` | `Demo@456` | Organisation Manager | Org profile, locations, user read/update, cameras read, incidents read, reports export |
| `analyst@vydrax.demo` | `Demo@456` | Read-only Analyst | Cameras, incidents, notifications, locations, reports, audit logs — all read-only |

Passwords are hashed with bcrypt at seed time via `app.core.security.get_password_hash`. Plaintext values never enter the database.

---

## 3. Sample Videos

No video files are bundled with this repository due to file size and licensing constraints. The `sample_data/videos/` directory contains only a `.gitkeep` placeholder.

### Accepted formats

| Format | Extension | Notes |
|---|---|---|
| MPEG-4 | `.mp4` | Recommended — broadest codec support |
| AVI | `.avi` | Supported; larger file sizes |
| WebM | `.webm` | Supported; good for web-sourced clips |

The backend enforces these MIME types in `app.services.video_service`. Files that do not match are rejected with HTTP 415.

### Maximum upload size

Configured via `MAX_UPLOAD_SIZE` in `.env` — default **500 MB**.

### Recommended test footage specs

| Property | Recommended value | Reason |
|---|---|---|
| Resolution | 720p (1280×720) or 1080p | Matches most seeded camera configs; avoids excessive frame processing time |
| Duration | 10–60 seconds | Enough frames for the analyser to generate events without long processing queues |
| Frame rate | 15–30 fps | Aligns with `detection.frame_sample_rate = 5` (every 5th frame is analysed) |
| Content | People walking, entering a space, standing still | Exercises fall, loitering, crowd, and intrusion detectors |

---

## 4. How to Add Test Footage

### Option A — Upload via the UI

1. Log in as `operator@vydrax.demo` (or any role with camera/video access).
2. Navigate to **Live Surveillance** → **Video Upload**.
3. Click **Choose File**, select an MP4/AVI/WebM clip, and confirm the upload.
4. The backend saves the file to the `uploads/` directory (configured by `UPLOAD_DIR` in `.env`, default `./uploads`).
5. On the video detail page click **Run Analysis**. Processing runs in a background worker; the status updates from PENDING → PROCESSING → COMPLETED.

### Option B — Place files manually then trigger via API

1. Copy your video file into `backend/uploads/` (create the directory if it does not exist).

2. Register the file via the API:

   ```bash
   curl -X POST http://localhost:8000/api/videos/upload \
     -H "Authorization: Bearer <token>" \
     -F "file=@/path/to/clip.mp4"
   ```

3. Note the `video_id` in the response, then start analysis:

   ```bash
   curl -X POST http://localhost:8000/api/videos/<video_id>/analyse \
     -H "Authorization: Bearer <token>"
   ```

4. Poll for status:

   ```bash
   curl http://localhost:8000/api/videos/<video_id>/status \
     -H "Authorization: Bearer <token>"
   ```

   The response includes `status` (PENDING/PROCESSING/COMPLETED/FAILED) and `progress` (0–100).

5. When `status` is COMPLETED, any detections above the confidence threshold appear as new incidents in the Incident Management page.

### Demo mode behaviour

If `DEMO_MODE=true` (the default), the AI pipeline generates simulated detections instead of running real model inference. All simulated results are marked `is_simulated=True` and labelled **[DEMO]** in the UI (requirement R5.7). No YOLO weights are required.

---

## 5. Resetting Demo Data

To wipe all seeded data and start fresh:

1. **Stop the backend** (`Ctrl+C` if running with `uvicorn`).

2. **Delete the SQLite database file** (default path relative to `backend/`):

   ```bash
   rm backend/vydrax.db
   ```

   If you configured a PostgreSQL or other database via `DATABASE_URL` in `.env`, drop and recreate the target database instead.

3. **Re-run Alembic migrations** to recreate all 21 tables:

   ```bash
   cd backend
   alembic upgrade head
   ```

4. **Re-seed** — the seed runs automatically on the next application start, or run it manually:

   ```bash
   python -m app.services.seed_service
   ```

5. Restart the backend:

   ```bash
   uvicorn app.main:app --reload
   ```

The seeder is idempotent: it checks the `roles` table row count before inserting anything, so it is safe to leave the auto-seed enabled in production-like setups.

---

## 6. Downloading Sample Footage

All sources below offer royalty-free video suitable for testing surveillance scenarios. Download short clips (10–60 s) at 720p or 1080p.

| Source | URL | Licence | Good for |
|---|---|---|---|
| Pexels Videos | https://www.pexels.com/videos/ | Pexels licence (free, no attribution required for most uses) | People walking, crowds, parking lots, building entrances |
| Pixabay Videos | https://pixabay.com/videos/ | Pixabay Content Licence (free) | Outdoor scenes, urban crowds, street footage |
| Coverr | https://coverr.co | Free (Coverr licence) | High-quality urban and indoor footage |
| Internet Archive — Prelinger | https://archive.org/details/prelinger | Public domain | Historic surveillance-style film footage |
| CAVIAR Test Sequences | https://homepages.inf.ed.ac.uk/rbf/CAVIARDATA1/ | Research use | Purpose-made pedestrian/activity benchmark clips |
| UT Interaction Dataset | https://cvrc.ece.utexas.edu/SDHA2010/Human_Interaction.html | Research use | Person-to-person interaction scenes (fight/fall testing) |

> Place downloaded clips in `sample_data/videos/` for reference, or directly into `backend/uploads/` to register them via the API.
