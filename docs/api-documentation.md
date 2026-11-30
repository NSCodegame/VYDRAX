# VYDRAX Platform — API Documentation

## Conventions

- Base URL: `http://localhost:8000` (development)
- All endpoints under `/api` require `Authorization: Bearer <token>` unless marked **Public**.
- Mutations return `{"data": ..., "message": "...", "success": true}`.
- Reads return objects or lists directly.
- Errors return `{"detail": "..."}` with an appropriate HTTP status code.
- Pagination: `?page=1&page_size=20` on list endpoints.

---

## Authentication (`/api/auth`)

### POST /api/auth/login
Login with email and password.

**Auth:** Public  
**Rate limit:** 10 requests/minute per IP

**Request body (JSON):**
```json
{
  "email": "admin@vydrax.demo",
  "password": "Admin@123"
}
```

**Response `200`:**
```json
{
  "access_token": "eyJhbGc...",
  "token_type": "bearer",
  "expires_in": 28800,
  "user": {
    "id": "uuid",
    "email": "admin@vydrax.demo",
    "username": "superadmin",
    "full_name": "Super Administrator",
    "role": "Super Administrator",
    "is_active": true
  }
}
```

**Errors:** `401 Invalid credentials`, `403 Account deactivated`

---

### POST /api/auth/logout
Record logout in audit log and invalidate client-side session.

**Auth:** Required  
**Request body:** None  
**Response `200`:** `{"message": "Logged out successfully"}`

---

### GET /api/auth/me
Return the authenticated user's profile.

**Auth:** Required  
**Response `200`:**
```json
{
  "id": "uuid",
  "email": "operator@vydrax.demo",
  "username": "operator1",
  "full_name": "John Operator",
  "role": "Surveillance Operator",
  "organisation_id": "uuid",
  "is_active": true,
  "last_login": "2025-01-15T10:30:00Z"
}
```

---

### POST /api/auth/forgot-password
Initiate password reset. Sends email with reset token.

**Auth:** Public  
**Request body:**
```json
{ "email": "user@example.com" }
```
**Response `200`:** `{"message": "Password reset email sent if address is registered"}`

---

### POST /api/auth/reset-password
Complete password reset.

**Auth:** Public  
**Request body:**
```json
{
  "token": "reset-token-from-email",
  "new_password": "NewSecureP@ss1"
}
```
**Response `200`:** `{"message": "Password updated successfully"}`

---

## Dashboard (`/api/dashboard`)

### GET /api/dashboard/overview
Live operational counts for the command centre.

**Auth:** Required  
**Response `200`:**
```json
{
  "total_cameras": 8,
  "online_cameras": 5,
  "offline_cameras": 2,
  "maintenance_cameras": 1,
  "total_incidents": 143,
  "active_incidents": 12,
  "critical_incidents": 3,
  "pending_verification": 7,
  "resolved_today": 4,
  "unread_notifications": 9
}
```

---

### GET /api/dashboard/analytics
Historical analytics for the last 30 days (charts).

**Auth:** Required  
**Response `200`:**
```json
{
  "incidents_by_severity": [
    {"severity": "CRITICAL", "count": 8},
    {"severity": "HIGH", "count": 23}
  ],
  "incidents_by_category": [
    {"category": "INTRUSION", "count": 15}
  ],
  "incidents_over_time": [
    {"date": "2025-01-01", "count": 4}
  ],
  "avg_response_time_minutes": 12.4,
  "notification_delivery_rate": 0.94
}
```

---

## Cameras (`/api/cameras`)

### GET /api/cameras
List all cameras. Supports pagination and filtering.

**Auth:** Required  
**Query params:** `page`, `page_size`, `location_id`, `status`, `camera_type`

**Response `200`:**
```json
{
  "items": [
    {
      "id": "uuid",
      "name": "Main Entrance Cam",
      "camera_type": "IP",
      "status": "ONLINE",
      "location_id": "uuid",
      "stream_url": "rtsp://...",
      "resolution": "1920x1080",
      "fps": 30,
      "is_recording": false,
      "last_heartbeat": "2025-01-15T10:29:00Z",
      "created_at": "2025-01-01T09:00:00Z"
    }
  ],
  "total": 8,
  "page": 1,
  "page_size": 20
}
```

---

### POST /api/cameras
Register a new camera.

**Auth:** Operator and above  
**Request body:**
```json
{
  "name": "Parking Lot Cam A",
  "description": "North parking area coverage",
  "location_id": "uuid",
  "camera_type": "RTSP",
  "stream_url": "rtsp://192.168.1.50:554/stream",
  "resolution": "1280x720",
  "fps": 25,
  "configuration": {}
}
```
**Response `201`:** Camera object.

---

### GET /api/cameras/{id}
Retrieve a single camera by ID.

**Auth:** Required  
**Response `200`:** Camera object.

---

### PUT /api/cameras/{id}
Update camera properties.

**Auth:** Operator and above  
**Request body:** Any subset of camera fields.  
**Response `200`:** Updated camera object.

---

### DELETE /api/cameras/{id}
Delete a camera registration.

**Auth:** Security Administrator and above  
**Response `200`:** `{"message": "Camera deleted"}`

---

### POST /api/cameras/{id}/connect
Attempt to connect to a camera. In demo mode, sets status to `ONLINE`.

**Auth:** Operator and above  
**Response `200`:** `{"status": "ONLINE", "message": "Camera connected (demo mode)"}`

---

### GET /api/cameras/{id}/status
Get current operational status.

**Auth:** Required  
**Response `200`:** `{"status": "ONLINE", "last_heartbeat": "2025-01-15T10:29:00Z"}`

---

## Locations (`/api/locations`)

### GET /api/locations
List all physical locations.

**Auth:** Required  
**Response `200`:** Array of location objects.

---

### POST /api/locations
Create a new monitoring location.

**Auth:** Security Administrator and above  
**Request body:**
```json
{
  "name": "Building A — Ground Floor",
  "description": "Main lobby and reception",
  "address": "12 Sector 5, New Delhi",
  "latitude": 28.6139,
  "longitude": 77.2090,
  "location_type": "INDOOR",
  "organisation_id": "uuid"
}
```
**Response `201`:** Location object.

---

### GET /api/locations/{id}
Get a single location.

**Auth:** Required  
**Response `200`:** Location object including `latitude`, `longitude`, `cameras` list.

---

### PUT /api/locations/{id}
Update location details.

**Auth:** Security Administrator and above  
**Response `200`:** Updated location object.

---

### DELETE /api/locations/{id}
Delete a location. Cascades to cameras and restricted zones.

**Auth:** Super Administrator  
**Response `200`:** `{"message": "Location deleted"}`

---

### GET /api/locations/{id}/cameras
List cameras at a specific location.

**Auth:** Required  
**Response `200`:** Array of camera objects.

---

## Videos (`/api/videos`)

### POST /api/videos/upload
Upload a video file for analysis.

**Auth:** Operator and above  
**Content-Type:** `multipart/form-data`  
**Form fields:** `file` (required), `camera_id` (optional), `description` (optional)  
**Constraints:** MP4, AVI, or WebM; max 500 MB.

**Response `201`:**
```json
{
  "id": "uuid",
  "filename": "a3b2c1d0-upload.mp4",
  "original_filename": "parking-lot-2025-01-15.mp4",
  "file_size": 52428800,
  "processing_status": "PENDING",
  "processing_progress": 0.0,
  "created_at": "2025-01-15T11:00:00Z"
}
```

---

### POST /api/videos/{id}/analyse
Queue a video for AI analysis.

**Auth:** Operator and above  
**Response `202`:** `{"message": "Analysis queued", "status": "PROCESSING"}`

---

### GET /api/videos/{id}/status
Poll processing progress.

**Auth:** Required  
**Response `200`:**
```json
{
  "id": "uuid",
  "processing_status": "PROCESSING",
  "processing_progress": 47.5,
  "analysis_results": null
}
```
When complete, `analysis_results` contains detection summary and created incident IDs.

---

### GET /api/videos
List uploaded videos with their processing status.

**Auth:** Required  
**Query params:** `page`, `page_size`, `status`  
**Response `200`:** Paginated list of video objects.

---

### DELETE /api/videos/{id}
Delete a video and its file from disk.

**Auth:** Security Administrator and above  
**Response `200`:** `{"message": "Video deleted"}`

---

## Incidents (`/api/incidents`)

### GET /api/incidents
List incidents with filtering and pagination.

**Auth:** Required  
**Query params:**

| Param | Type | Description |
|---|---|---|
| `page` | int | Page number (default 1) |
| `page_size` | int | Items per page (default 20) |
| `severity` | string | Filter by severity tier |
| `category` | string | Filter by incident category |
| `verification_status` | string | PENDING / CONFIRMED / FALSE_POSITIVE / UNDER_REVIEW |
| `camera_id` | uuid | Filter by camera |
| `location_id` | uuid | Filter by location |
| `date_from` | ISO date | Start of date range |
| `date_to` | ISO date | End of date range |
| `is_resolved` | bool | Filter resolved/unresolved |

**Response `200`:**
```json
{
  "items": [
    {
      "id": "VYDRAX-INC-A1B2C3D4",
      "category": "INTRUSION",
      "severity": "HIGH",
      "title": "Restricted Zone Intrusion",
      "verification_status": "PENDING",
      "camera_id": "uuid",
      "location_id": "uuid",
      "detection_confidence": 0.87,
      "assigned_to": null,
      "resolved_at": null,
      "is_demo": true,
      "created_at": "2025-01-15T09:14:00Z"
    }
  ],
  "total": 143,
  "page": 1,
  "page_size": 20
}
```

---

### POST /api/incidents
Manually create an incident.

**Auth:** Operator and above  
**Request body:**
```json
{
  "category": "UNAUTHORIZED_ACCESS",
  "severity": "HIGH",
  "title": "Tailgating Detected at Gate B",
  "description": "Person followed badge holder through secured door.",
  "camera_id": "uuid",
  "location_id": "uuid",
  "detection_confidence": 0.72
}
```
**Response `201`:** Incident object.

---

### GET /api/incidents/{id}
Full incident detail including notes, assignments, response actions, and notification history.

**Auth:** Required  
**Response `200`:**
```json
{
  "id": "VYDRAX-INC-A1B2C3D4",
  "category": "FALL_DETECTED",
  "severity": "HIGH",
  "title": "Person Fall Detected",
  "description": "...",
  "camera_id": "uuid",
  "location_id": "uuid",
  "detection_confidence": 0.91,
  "evidence_snapshot_url": "/uploads/snapshot-abc.jpg",
  "detection_data": {"type": "fall", "bbox": [...]},
  "verification_status": "PENDING",
  "assigned_to": null,
  "resolved_at": null,
  "resolution_notes": null,
  "is_demo": true,
  "notes": [],
  "assignments": [],
  "response_actions": [],
  "notifications": [],
  "created_at": "2025-01-15T09:14:00Z",
  "updated_at": "2025-01-15T09:14:00Z"
}
```

---

### PUT /api/incidents/{id}
Update incident metadata (title, description, severity, assignment).

**Auth:** Operator and above  
**Response `200`:** Updated incident object.

---

### POST /api/incidents/{id}/verify
Set verification status.

**Auth:** Operator and above  
**Request body:** `{"status": "CONFIRMED", "notes": "Reviewed footage — confirmed intrusion."}`  
**Response `200`:** `{"verification_status": "CONFIRMED"}`

Accepted status values: `CONFIRMED`, `FALSE_POSITIVE`, `UNDER_REVIEW`

---

### POST /api/incidents/{id}/assign
Assign incident to an operator.

**Auth:** Security Administrator and above  
**Request body:** `{"user_id": "uuid", "notes": "Assigned to night shift."}`  
**Response `200`:** Assignment record.

---

### POST /api/incidents/{id}/escalate
Escalate severity one tier up and trigger emergency panel.

**Auth:** Security Administrator and above  
**Request body:** `{"notes": "Escalating — suspect still on premises."}`  
**Response `200`:** Updated incident.

---

### POST /api/incidents/{id}/resolve
Mark incident as resolved.

**Auth:** Operator and above  
**Request body:** `{"resolution_notes": "False alarm — maintenance crew authorised."}`  
**Response `200`:** `{"resolved_at": "2025-01-15T10:00:00Z"}`

---

### POST /api/incidents/{id}/notes
Add a triage note to an incident.

**Auth:** Operator and above  
**Request body:** `{"content": "Reviewed CCTV footage at 09:12. Person appears to be a contractor."}`  
**Response `201`:** Note object with `id`, `content`, `user_id`, `created_at`.

---

## Notifications (`/api/notifications`)

### GET /api/notifications
Paginated list of notifications for the authenticated user.

**Auth:** Required  
**Query params:** `page`, `page_size`, `channel`, `status`  
**Response `200`:**
```json
{
  "items": [
    {
      "id": "uuid",
      "incident_id": "VYDRAX-INC-A1B2C3D4",
      "channel": "DASHBOARD",
      "title": "Critical Incident Alert",
      "message": "Fight detected at Main Entrance.",
      "severity": "CRITICAL",
      "status": "SENT",
      "sent_at": "2025-01-15T09:14:05Z",
      "acknowledged_at": null,
      "created_at": "2025-01-15T09:14:00Z"
    }
  ],
  "total": 24
}
```

---

### GET /api/notifications/unread-count
Return count of unread (non-acknowledged) notifications.

**Auth:** Required  
**Response `200`:** `{"unread_count": 9}`

---

### POST /api/notifications/{id}/acknowledge
Mark a notification as acknowledged.

**Auth:** Required  
**Response `200`:** `{"status": "ACKNOWLEDGED", "acknowledged_at": "2025-01-15T10:05:00Z"}`

---

### POST /api/notifications/test
Send a test notification to verify channel configuration.

**Auth:** Security Administrator and above  
**Request body:** `{"channel": "EMAIL", "recipient": "admin@example.com"}`  
**Response `200`:** `{"message": "Test notification dispatched", "status": "SENT"}`

---

## Emergency Response (`/api/emergency`)

### GET /api/emergency/contacts
List emergency contacts.

**Auth:** Required  
**Response `200`:** Array of contact objects with `id`, `name`, `role`, `phone`, `email`, `service_type`, `priority`, `is_active`.

---

### POST /api/emergency/contacts
Add an emergency contact.

**Auth:** Security Administrator and above  
**Request body:**
```json
{
  "name": "Police Control Room",
  "role": "Law Enforcement",
  "phone": "112",
  "email": "control@police.gov.in",
  "service_type": "POLICE",
  "priority": 1
}
```
**Response `201`:** Contact object.

---

### GET /api/emergency/contacts/{id}
Get a single emergency contact.

**Auth:** Required  
**Response `200`:** Contact object.

---

### PUT /api/emergency/contacts/{id}
Update an emergency contact.

**Auth:** Security Administrator and above  
**Response `200`:** Updated contact object.

---

### DELETE /api/emergency/contacts/{id}
Delete a contact.

**Auth:** Super Administrator  
**Response `200`:** `{"message": "Contact deleted"}`

---

### POST /api/emergency/actions
Record a manually confirmed emergency response action. Requires `confirmed: true` to prevent accidental dispatches.

**Auth:** Operator and above  
**Request body:**
```json
{
  "incident_id": "VYDRAX-INC-A1B2C3D4",
  "action_type": "CALL_EMS",
  "description": "Called ambulance for fallen person",
  "contact_id": "uuid",
  "confirmed": true
}
```
**Response `201`:** Response action record.

---

### GET /api/emergency/actions/{incident_id}
Retrieve all response actions for a given incident.

**Auth:** Required  
**Response `200`:** Array of response action objects.

---

## AI Chatbot (`/api/assistant`)

### POST /api/assistant/chat
Send a message and receive a response grounded in database data.

**Auth:** Required  
**Request body:**
```json
{
  "message": "How many critical incidents occurred in the last 24 hours?",
  "conversation_id": "uuid"
}
```
If `conversation_id` is omitted, a new conversation is created automatically.

**Response `200`:**
```json
{
  "conversation_id": "uuid",
  "message": {
    "id": "uuid",
    "role": "ASSISTANT",
    "content": "There have been 3 critical incidents in the last 24 hours: ...",
    "incident_refs": ["VYDRAX-INC-A1B2C3D4"],
    "created_at": "2025-01-15T10:30:05Z"
  }
}
```

---

### GET /api/assistant/conversations
List all conversations for the authenticated user.

**Auth:** Required  
**Response `200`:** Array of conversation summaries with `id`, `title`, `updated_at`.

---

### GET /api/assistant/conversations/{id}
Get a conversation with full message history.

**Auth:** Required  
**Response `200`:** Conversation object including `messages` array.

---

### DELETE /api/assistant/conversations/{id}
Delete a conversation and its messages.

**Auth:** Required  
**Response `200`:** `{"message": "Conversation deleted"}`

---

## Reports (`/api/reports`)

### GET /api/reports/incidents
Export incidents as CSV or PDF.

**Auth:** Operator and above  
**Query params:** `format` (`csv` or `pdf`), `date_from`, `date_to`, `severity`, `category`  
**Response:** File download with appropriate `Content-Type` and `Content-Disposition` header.

Example: `GET /api/reports/incidents?format=csv&date_from=2025-01-01&date_to=2025-01-31`

---

### GET /api/reports/{id}/pdf
Export a single incident as a detailed PDF report.

**Auth:** Operator and above  
**Response:** PDF file download.

---

### GET /api/reports/analytics
Export analytics summary as PDF.

**Auth:** Security Administrator and above  
**Query params:** `date_from`, `date_to`  
**Response:** PDF file download.

---

## Administration (`/api/admin`)

### GET /api/admin/users
List all users.

**Auth:** Super Administrator / Organisation Manager  
**Query params:** `page`, `page_size`, `role`, `is_active`  
**Response `200`:** Paginated list of user objects including role name.

---

### POST /api/admin/users
Create a new user account.

**Auth:** Super Administrator  
**Request body:**
```json
{
  "email": "newuser@example.com",
  "username": "newuser",
  "full_name": "Jane Doe",
  "password": "SecureP@ss1",
  "role_id": "uuid",
  "organisation_id": "uuid"
}
```
**Response `201`:** User object (no password hash).

---

### PUT /api/admin/users/{id}
Update user details, role, or active status.

**Auth:** Super Administrator  
**Response `200`:** Updated user object.

---

### DELETE /api/admin/users/{id}
Deactivate (soft-delete) a user account.

**Auth:** Super Administrator  
**Response `200`:** `{"message": "User deactivated"}`

---

### GET /api/admin/settings
Retrieve system settings grouped by category.

**Auth:** Security Administrator and above  
**Response `200`:** Object with categories as keys, each containing an array of `{key, value, description, is_sensitive}` entries. Sensitive values are masked as `"***"`.

---

### PUT /api/admin/settings
Update one or more system settings.

**Auth:** Super Administrator  
**Request body:** `{"settings": [{"key": "alert_severity_threshold", "value": "HIGH"}]}`  
**Response `200`:** `{"updated": 1}`

---

### GET /api/admin/audit-logs
Paginated audit log viewer.

**Auth:** Super Administrator / Security Administrator  
**Query params:** `page`, `page_size`, `user_id`, `action`, `resource_type`, `date_from`, `date_to`  
**Response `200`:** Paginated list with `id`, `user_id`, `action`, `resource_type`, `resource_id`, `ip_address`, `created_at`.

---

### GET /api/admin/model-registry
List AI model registry entries.

**Auth:** Security Administrator and above  
**Response `200`:** Array with `name`, `version`, `model_type`, `is_active`, `is_loaded`, `last_used`.

---

### GET /api/admin/system-health
Aggregate health check: database, storage, AI detectors, background scheduler.

**Auth:** Super Administrator  
**Response `200`:**
```json
{
  "database": "healthy",
  "uploads_dir": "healthy",
  "detectors": {
    "yolo": false,
    "pose": false,
    "fire_smoke": true
  },
  "scheduler": "running",
  "demo_mode": true
}
```

---

## Health Check

### GET /health
Unauthenticated liveness probe.

**Auth:** Public  
**Response `200`:** `{"status": "ok", "version": "1.0.0", "demo_mode": true}`

---

## WebSocket Protocol

**Endpoint:** `ws://localhost:8000/ws?token=<jwt>`

After connecting, the server sends events as JSON messages. All events follow this envelope:

```json
{
  "type": "<event_type>",
  "data": { ... }
}
```

### Event Types

#### `incident_created`
Fired when a new incident is created (by pipeline or manually).

```json
{
  "type": "incident_created",
  "data": {
    "id": "VYDRAX-INC-A1B2C3D4",
    "category": "INTRUSION",
    "severity": "HIGH",
    "title": "Restricted Zone Intrusion",
    "camera_id": "uuid",
    "created_at": "2025-01-15T09:14:00Z"
  }
}
```

#### `notification`
A new alert has been created for the user.

```json
{
  "type": "notification",
  "data": {
    "id": "uuid",
    "title": "Critical Incident Alert",
    "message": "Fight detected at Main Entrance.",
    "severity": "CRITICAL",
    "channel": "DASHBOARD"
  }
}
```

#### `camera_status`
A camera's operational status has changed.

```json
{
  "type": "camera_status",
  "data": {
    "camera_id": "uuid",
    "name": "Main Entrance Cam",
    "status": "OFFLINE",
    "timestamp": "2025-01-15T10:00:00Z"
  }
}
```

#### `incident_updated`
An existing incident has been modified (verified, assigned, resolved).

```json
{
  "type": "incident_updated",
  "data": {
    "id": "VYDRAX-INC-A1B2C3D4",
    "verification_status": "CONFIRMED",
    "severity": "HIGH"
  }
}
```

### Client-Side Connection Example

```typescript
const ws = new WebSocket(`ws://localhost:8000/ws?token=${token}`);

ws.onmessage = (event) => {
  const { type, data } = JSON.parse(event.data);
  if (type === 'incident_created') {
    // show alert banner, increment badge count
  }
};
```

### Connection Lifecycle

- The server validates the JWT from the query parameter on connection. Invalid tokens cause an immediate close with code 1008.
- If the token expires during a session, the client must reconnect with a fresh token.
- The server does not send a heartbeat ping. Clients should implement their own reconnect logic on `onclose`.
