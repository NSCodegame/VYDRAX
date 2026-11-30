# VYDRAX Platform — Database Schema

## Overview

The schema contains 21 tables managed by Alembic. All primary keys are UUID strings (36 characters). All timestamps are stored in UTC with timezone information.

Migration file: `backend/alembic/versions/001_initial_schema.py`  
Run with: `alembic upgrade head`

---

## Entity-Relationship Overview

```
organisations
  │
  ├──< locations
  │        │
  │        ├──< cameras
  │        │        │
  │        │        ├──< camera_streams
  │        │        ├──< restricted_zones
  │        │        ├──< detections
  │        │        ├──< videos
  │        │        └──< incidents ──< incident_notes
  │        │                       ──< incident_assignments
  │        │                       ──< response_actions
  │        │                       ──< notifications
  │        │                       ──< detections
  │        └──< restricted_zones
  │
  ├──< users
  │        │
  │        ├── roles (FK)
  │        ├──< chat_conversations ──< chat_messages
  │        ├──< audit_logs
  │        ├──< incident_assignments (assigned_by / assigned_to)
  │        ├──< incident_notes
  │        └──< response_actions
  │
  └──< emergency_contacts
           └──< response_actions (contact FK)

system_settings     (global key-value store, no FK)
model_registry      (AI model catalogue, no FK)
notification_recipients (FK → notifications)
```

---

## Tables

### `organisations`

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | VARCHAR(36) PK | No | UUID |
| `name` | VARCHAR(255) | No | Organisation name |
| `description` | TEXT | Yes | Optional description |
| `address` | VARCHAR(500) | Yes | Street address |
| `city` | VARCHAR(100) | Yes | City |
| `state` | VARCHAR(100) | Yes | State or province |
| `country` | VARCHAR(100) | Yes | Country |
| `phone` | VARCHAR(50) | Yes | Contact phone |
| `email` | VARCHAR(255) | Yes | Contact email |
| `logo_url` | VARCHAR(500) | Yes | URL to logo image |
| `settings` | JSON | No | Custom settings dict |
| `created_at` | DATETIME TZ | No | Record creation time |
| `updated_at` | DATETIME TZ | No | Last update time |

**Relationships:** One-to-many with `locations`, `users`, `emergency_contacts`.

---

### `locations`

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | VARCHAR(36) PK | No | UUID |
| `name` | VARCHAR(255) | No | Location name |
| `description` | TEXT | Yes | Description |
| `address` | VARCHAR(500) | Yes | Physical address |
| `latitude` | FLOAT | Yes | WGS84 latitude |
| `longitude` | FLOAT | Yes | WGS84 longitude |
| `organisation_id` | VARCHAR(36) FK | No | → `organisations.id` CASCADE |
| `location_type` | VARCHAR(100) | Yes | e.g. INDOOR, OUTDOOR, CAMPUS |
| `is_active` | BOOLEAN | No | Whether location is active |
| `floor_plan_url` | VARCHAR(500) | Yes | URL to floor plan image |
| `created_at` | DATETIME TZ | No | — |
| `updated_at` | DATETIME TZ | No | — |

**Indexes:** `ix_locations_org_active` on (`organisation_id`, `is_active`)

---

### `roles`

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | VARCHAR(36) PK | No | UUID |
| `name` | VARCHAR(100) UNIQUE | No | Role display name |
| `description` | VARCHAR(255) | Yes | Role description |
| `permissions` | JSON | No | Permission flags dict |
| `is_system` | BOOLEAN | No | True for built-in roles |
| `created_at` | DATETIME TZ | No | — |
| `updated_at` | DATETIME TZ | No | — |

Built-in role names: `Super Administrator`, `Security Administrator`, `Surveillance Operator`, `Emergency Response Operator`, `Organisation Manager`, `Read-only Analyst`.

---

### `users`

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | VARCHAR(36) PK | No | UUID |
| `email` | VARCHAR(255) UNIQUE | No | Login email |
| `username` | VARCHAR(100) UNIQUE | No | Display username |
| `full_name` | VARCHAR(255) | Yes | Full display name |
| `hashed_password` | VARCHAR(255) | No | bcrypt hash |
| `role_id` | VARCHAR(36) FK | Yes | → `roles.id` SET NULL |
| `organisation_id` | VARCHAR(36) FK | Yes | → `organisations.id` SET NULL |
| `is_active` | BOOLEAN | No | Account enabled flag |
| `is_superuser` | BOOLEAN | No | Bypass permission checks |
| `last_login` | DATETIME TZ | Yes | Last successful login |
| `created_at` | DATETIME TZ | No | — |
| `updated_at` | DATETIME TZ | No | — |

**Indexes:** `ix_users_email_active` on (`email`, `is_active`)

---

### `cameras`

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | VARCHAR(36) PK | No | UUID |
| `name` | VARCHAR(255) | No | Human-readable name |
| `description` | TEXT | Yes | Camera description |
| `location_id` | VARCHAR(36) FK | No | → `locations.id` CASCADE |
| `camera_type` | ENUM | No | IP / USB / RTSP / FILE |
| `stream_url` | VARCHAR(1000) | Yes | RTSP or HTTP stream URL |
| `status` | ENUM | No | ONLINE / OFFLINE / MAINTENANCE / ERROR |
| `resolution` | VARCHAR(50) | Yes | e.g. `1920x1080` |
| `fps` | INTEGER | Yes | Frames per second |
| `is_recording` | BOOLEAN | No | Whether actively recording |
| `last_heartbeat` | DATETIME TZ | Yes | Last connectivity check |
| `configuration` | JSON | No | Custom config dict |
| `created_at` | DATETIME TZ | No | — |
| `updated_at` | DATETIME TZ | No | — |

**Indexes:** `ix_cameras_loc_status` on (`location_id`, `status`)

---

### `camera_streams`

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | VARCHAR(36) PK | No | UUID |
| `camera_id` | VARCHAR(36) FK | No | → `cameras.id` CASCADE |
| `stream_type` | VARCHAR(50) | No | HLS / WebRTC / RTSP |
| `stream_url` | VARCHAR(1000) | No | Active stream endpoint |
| `is_active` | BOOLEAN | No | Whether stream is live |
| `started_at` | DATETIME TZ | No | Stream start time |

---

### `restricted_zones`

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | VARCHAR(36) PK | No | UUID |
| `name` | VARCHAR(255) | No | Zone name |
| `description` | TEXT | Yes | — |
| `location_id` | VARCHAR(36) FK | No | → `locations.id` CASCADE |
| `camera_id` | VARCHAR(36) FK | Yes | → `cameras.id` SET NULL |
| `zone_type` | VARCHAR(100) | No | e.g. RESTRICTED_ACCESS, PERIMETER |
| `polygon_coords` | JSON | No | Array of `[x, y]` pairs (pixel coords) |
| `schedule` | JSON | Yes | Active time windows |
| `is_active` | BOOLEAN | No | Whether zone rules are enforced |
| `severity` | VARCHAR(50) | No | Intrusion severity level |
| `created_at` | DATETIME TZ | No | — |
| `updated_at` | DATETIME TZ | No | — |

---

### `videos`

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | VARCHAR(36) PK | No | UUID |
| `filename` | VARCHAR(255) | No | UUID-based stored filename |
| `original_filename` | VARCHAR(255) | No | Original upload filename |
| `file_path` | VARCHAR(1000) | No | Absolute path on disk |
| `file_size` | INTEGER | No | Size in bytes |
| `duration` | FLOAT | Yes | Duration in seconds |
| `resolution` | VARCHAR(50) | Yes | e.g. `1920x1080` |
| `fps` | FLOAT | Yes | Frame rate |
| `format` | VARCHAR(20) | Yes | e.g. `mp4` |
| `camera_id` | VARCHAR(36) FK | Yes | → `cameras.id` SET NULL |
| `upload_by` | VARCHAR(36) FK | Yes | → `users.id` SET NULL |
| `processing_status` | ENUM | No | PENDING / PROCESSING / COMPLETED / FAILED |
| `processing_progress` | FLOAT | No | 0.0–100.0 percentage |
| `analysis_results` | JSON | Yes | Pipeline output summary |
| `is_demo` | BOOLEAN | No | True for demo uploads |
| `created_at` | DATETIME TZ | No | — |
| `updated_at` | DATETIME TZ | No | — |

**Indexes:** `ix_videos_status_created` on (`processing_status`, `created_at`)

---

### `incidents`

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | VARCHAR(50) PK | No | `VYDRAX-INC-XXXXXXXX` format |
| `category` | ENUM | No | INTRUSION / VIOLENCE / FALL_DETECTED / FIRE_SMOKE / SUSPICIOUS_OBJECT / CROWD_ANOMALY / LOITERING / UNAUTHORIZED_ACCESS / PERIMETER_BREACH / WEAPON_DETECTED / OTHER |
| `severity` | ENUM | No | INFORMATIONAL / LOW / MEDIUM / HIGH / CRITICAL |
| `title` | VARCHAR(255) | No | Short incident title |
| `description` | TEXT | Yes | Detailed description |
| `camera_id` | VARCHAR(36) FK | Yes | → `cameras.id` SET NULL |
| `location_id` | VARCHAR(36) FK | Yes | → `locations.id` SET NULL |
| `detection_confidence` | FLOAT | Yes | AI confidence score 0–1 |
| `evidence_snapshot_url` | VARCHAR(500) | Yes | URL to snapshot image |
| `video_clip_url` | VARCHAR(500) | Yes | URL to relevant clip |
| `detection_data` | JSON | Yes | Raw detection output |
| `verification_status` | ENUM | No | PENDING / CONFIRMED / FALSE_POSITIVE / UNDER_REVIEW |
| `assigned_to` | VARCHAR(36) FK | Yes | → `users.id` SET NULL |
| `resolved_at` | DATETIME TZ | Yes | Resolution timestamp |
| `resolution_notes` | TEXT | Yes | Operator resolution notes |
| `is_demo` | BOOLEAN | No | True for seeded/simulated incidents |
| `created_at` | DATETIME TZ | No | — |
| `updated_at` | DATETIME TZ | No | — |

**Indexes:**
- `ix_incidents_sev_status` on (`severity`, `verification_status`)
- `ix_incidents_created_sev` on (`created_at`, `severity`)

---

### `incident_notes`

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | VARCHAR(36) PK | No | UUID |
| `incident_id` | VARCHAR(50) FK | No | → `incidents.id` CASCADE |
| `user_id` | VARCHAR(36) FK | No | → `users.id` CASCADE |
| `content` | TEXT | No | Note text |
| `created_at` | DATETIME TZ | No | — |

---

### `incident_assignments`

Audit trail of every assignment operation.

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | VARCHAR(36) PK | No | UUID |
| `incident_id` | VARCHAR(50) FK | No | → `incidents.id` CASCADE |
| `assigned_by` | VARCHAR(36) FK | No | → `users.id` CASCADE |
| `assigned_to` | VARCHAR(36) FK | No | → `users.id` CASCADE |
| `notes` | TEXT | Yes | Assignment notes |
| `created_at` | DATETIME TZ | No | — |

---

### `response_actions`

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | VARCHAR(36) PK | No | UUID |
| `incident_id` | VARCHAR(50) FK | No | → `incidents.id` CASCADE |
| `user_id` | VARCHAR(36) FK | Yes | → `users.id` SET NULL |
| `action_type` | VARCHAR(100) | No | DISPATCH_SECURITY / CALL_EMS / ALARM / NOTIFY / ESCALATE |
| `description` | TEXT | Yes | Action description |
| `contact_id` | VARCHAR(36) FK | Yes | → `emergency_contacts.id` SET NULL |
| `status` | VARCHAR(50) | No | INITIATED / DISPATCHED / COMPLETED / FAILED |
| `result` | JSON | Yes | Action result metadata |
| `created_at` | DATETIME TZ | No | — |

---

### `detections`

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | VARCHAR(36) PK | No | UUID |
| `camera_id` | VARCHAR(36) FK | No | → `cameras.id` CASCADE |
| `incident_id` | VARCHAR(50) FK | Yes | → `incidents.id` SET NULL |
| `detection_type` | ENUM | No | PERSON / WEAPON / FIRE / SMOKE / FALL / FIGHT / ABANDONED_OBJECT / ANOMALY / ZONE_INTRUSION / VEHICLE / OTHER |
| `model_name` | VARCHAR(100) | No | Detector registry name |
| `model_version` | VARCHAR(50) | Yes | Model version string |
| `confidence` | FLOAT | No | Confidence score 0–1 |
| `bounding_box` | JSON | No | `{"x": f, "y": f, "w": f, "h": f}` normalised 0–1 |
| `metadata` | JSON | Yes | Detector-specific data |
| `frame_number` | INTEGER | Yes | Source frame index |
| `timestamp` | DATETIME TZ | No | Detection time |
| `is_demo` | BOOLEAN | No | Simulated detection flag |
| `created_at` | DATETIME TZ | No | — |

**Indexes:** `ix_detections_cam_time` on (`camera_id`, `timestamp`)

---

### `model_registry`

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | VARCHAR(36) PK | No | UUID |
| `name` | VARCHAR(100) UNIQUE | No | Model identifier |
| `version` | VARCHAR(50) | No | Version string |
| `model_type` | VARCHAR(100) | No | OBJECT_DETECTION / POSE / ACTION / VLM |
| `file_path` | VARCHAR(500) | Yes | Path to weights file |
| `is_active` | BOOLEAN | No | Enabled flag |
| `is_loaded` | BOOLEAN | No | Currently in memory |
| `accuracy_metrics` | JSON | Yes | mAP, precision, recall |
| `configuration` | JSON | No | Model parameters |
| `last_used` | DATETIME TZ | Yes | Last inference timestamp |
| `created_at` | DATETIME TZ | No | — |
| `updated_at` | DATETIME TZ | No | — |

---

### `notifications`

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | VARCHAR(36) PK | No | UUID |
| `incident_id` | VARCHAR(50) FK | Yes | → `incidents.id` CASCADE |
| `user_id` | VARCHAR(36) FK | Yes | → `users.id` SET NULL |
| `channel` | ENUM | No | DASHBOARD / EMAIL / SMS |
| `title` | VARCHAR(255) | No | Alert title |
| `message` | TEXT | No | Alert body |
| `severity` | VARCHAR(50) | No | Severity label |
| `status` | ENUM | No | QUEUED / SENT / DELIVERED / FAILED / ACKNOWLEDGED |
| `sent_at` | DATETIME TZ | Yes | When dispatched |
| `delivered_at` | DATETIME TZ | Yes | Delivery confirmation |
| `acknowledged_at` | DATETIME TZ | Yes | When operator acknowledged |
| `error_message` | TEXT | Yes | Delivery error detail |
| `retry_count` | INTEGER | No | Retry attempt count |
| `created_at` | DATETIME TZ | No | — |

**Indexes:** `ix_notifications_status_channel` on (`status`, `channel`)

---

### `notification_recipients`

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | VARCHAR(36) PK | No | UUID |
| `notification_id` | VARCHAR(36) FK | No | → `notifications.id` CASCADE |
| `recipient_type` | VARCHAR(50) | No | EMAIL / PHONE / USER_ID / ROLE |
| `recipient_value` | VARCHAR(255) | No | Email address, phone, or ID |
| `delivery_status` | VARCHAR(50) | No | PENDING / SENT / FAILED |
| `delivered_at` | DATETIME TZ | Yes | Delivery timestamp |

---

### `emergency_contacts`

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | VARCHAR(36) PK | No | UUID |
| `name` | VARCHAR(255) | No | Contact name |
| `role` | VARCHAR(100) | Yes | Job role or title |
| `phone` | VARCHAR(50) | No | Phone number |
| `email` | VARCHAR(255) | Yes | Email address |
| `service_type` | ENUM | No | POLICE / AMBULANCE / FIRE / GENERAL_EMERGENCY / ORGANISATION / CARETAKER |
| `priority` | INTEGER | No | 1 = highest priority |
| `is_active` | BOOLEAN | No | Active in contact list |
| `notes` | TEXT | Yes | Additional notes |
| `organisation_id` | VARCHAR(36) FK | Yes | → `organisations.id` SET NULL |
| `created_at` | DATETIME TZ | No | — |
| `updated_at` | DATETIME TZ | No | — |

---

### `chat_conversations`

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | VARCHAR(36) PK | No | UUID |
| `user_id` | VARCHAR(36) FK | No | → `users.id` CASCADE |
| `title` | VARCHAR(255) | No | Conversation title |
| `is_active` | BOOLEAN | No | Whether conversation is open |
| `created_at` | DATETIME TZ | No | — |
| `updated_at` | DATETIME TZ | No | — |

---

### `chat_messages`

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | VARCHAR(36) PK | No | UUID |
| `conversation_id` | VARCHAR(36) FK | No | → `chat_conversations.id` CASCADE |
| `role` | ENUM | No | USER / ASSISTANT / SYSTEM |
| `content` | TEXT | No | Message text |
| `incident_refs` | JSON | Yes | Referenced incident IDs |
| `created_at` | DATETIME TZ | No | — |

---

### `audit_logs`

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | VARCHAR(36) PK | No | UUID |
| `user_id` | VARCHAR(36) FK | Yes | → `users.id` SET NULL |
| `action` | VARCHAR(100) | No | Action code e.g. `LOGIN`, `INCIDENT_RESOLVED` |
| `resource_type` | VARCHAR(100) | No | Entity type e.g. `incident`, `camera`, `user` |
| `resource_id` | VARCHAR(100) | Yes | Entity ID |
| `details` | JSON | Yes | Additional context |
| `ip_address` | VARCHAR(45) | Yes | Client IP (IPv4 or IPv6) |
| `user_agent` | VARCHAR(500) | Yes | Browser/client user-agent |
| `created_at` | DATETIME TZ | No | — |

**Indexes:** `ix_audit_action_res` on (`action`, `resource_type`)

Audit log rows are never updated or deleted through the application.

---

### `system_settings`

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | VARCHAR(36) PK | No | UUID |
| `key` | VARCHAR(100) UNIQUE | No | Setting key |
| `value` | TEXT | No | Setting value (always string) |
| `value_type` | VARCHAR(50) | No | string / int / float / bool / json |
| `category` | VARCHAR(100) | No | Grouping category |
| `description` | TEXT | Yes | Human-readable description |
| `is_sensitive` | BOOLEAN | No | Mask value in API responses |
| `updated_by` | VARCHAR(36) FK | Yes | → `users.id` SET NULL |
| `updated_at` | DATETIME TZ | No | — |
| `created_at` | DATETIME TZ | No | — |

---

## Notes on Data Integrity

- All `CASCADE` foreign keys ensure child rows are removed when the parent is deleted (e.g. deleting a location removes its cameras, which removes their detections).
- `SET NULL` foreign keys preserve child rows but clear the reference (e.g. deleting a user does not delete their incidents, but clears `assigned_to`).
- Soft-delete for users is implemented via the `is_active` flag; rows are never physically removed.
- Incidents use a human-readable primary key (`VYDRAX-INC-XXXXXXXX`) rather than a UUID to make references in reports and communications easy to verify.
- The `is_demo` flag on incidents, detections, and videos allows live data to coexist with seeded demo data.
