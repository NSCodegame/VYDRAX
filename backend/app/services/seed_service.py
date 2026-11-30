"""
VYDRAX Demo Data Seed Service
==============================
Idempotent seeder that populates the database with demonstration data on
first startup. Safe to call on every boot — exits immediately if seed data
is already present (detected by a non-empty `roles` table).

Demo credentials
----------------
  Super Administrator : admin@vydrax.demo  /  Admin@123   (is_superuser=True)
  Security Admin      : secadmin@vydrax.demo / Demo@456
  Surveillance Op     : operator@vydrax.demo / Demo@456
  Emergency Response  : emergency@vydrax.demo / Demo@456
  Org Manager         : manager@vydrax.demo / Demo@456
  Read-only Analyst   : analyst@vydrax.demo / Demo@456

WARNING: These are DEMO passwords only. Never reuse in production.
"""

import logging
import random
from datetime import datetime, timedelta, timezone
from typing import List

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_password_hash
from app.database.session import AsyncSessionLocal
from app.models import (
    AuditLog,
    Camera,
    CameraStatus,
    CameraType,
    EmergencyContact,
    EmergencyServiceType,
    Incident,
    IncidentCategory,
    IncidentSeverity,
    Location,
    Notification,
    NotificationChannel,
    NotificationStatus,
    Organisation,
    Role,
    SystemSetting,
    User,
    VerificationStatus,
    generate_incident_id,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _now() -> datetime:
    return datetime.now(timezone.utc)


def _days_ago(n: int) -> datetime:
    return _now() - timedelta(days=n)


# ---------------------------------------------------------------------------
# Role seed data
# ---------------------------------------------------------------------------

ROLES = [
    {
        "name": "Super Administrator",
        "description": "Full unrestricted platform access.",
        "is_system": True,
        "permissions": {
            "users": ["create", "read", "update", "delete"],
            "roles": ["create", "read", "update", "delete"],
            "organisations": ["create", "read", "update", "delete"],
            "locations": ["create", "read", "update", "delete"],
            "cameras": ["create", "read", "update", "delete"],
            "incidents": ["create", "read", "update", "delete"],
            "notifications": ["create", "read", "update", "delete"],
            "emergency_contacts": ["create", "read", "update", "delete"],
            "system_settings": ["create", "read", "update", "delete"],
            "audit_logs": ["read"],
            "reports": ["read", "export"],
            "ai_models": ["read", "update"],
        },
    },
    {
        "name": "Security Administrator",
        "description": "Manages security policies, users, and camera configuration.",
        "is_system": True,
        "permissions": {
            "users": ["create", "read", "update"],
            "roles": ["read"],
            "organisations": ["read", "update"],
            "locations": ["create", "read", "update"],
            "cameras": ["create", "read", "update", "delete"],
            "incidents": ["create", "read", "update", "delete"],
            "notifications": ["create", "read", "update"],
            "emergency_contacts": ["create", "read", "update"],
            "system_settings": ["read", "update"],
            "audit_logs": ["read"],
            "reports": ["read", "export"],
        },
    },
    {
        "name": "Surveillance Operator",
        "description": "Monitors live feeds and manages incident triage.",
        "is_system": True,
        "permissions": {
            "cameras": ["read"],
            "incidents": ["create", "read", "update"],
            "notifications": ["read", "update"],
            "locations": ["read"],
            "reports": ["read"],
        },
    },
    {
        "name": "Emergency Response Operator",
        "description": "Coordinates emergency dispatches and response actions.",
        "is_system": True,
        "permissions": {
            "incidents": ["read", "update"],
            "emergency_contacts": ["read"],
            "notifications": ["read", "update"],
            "locations": ["read"],
            "cameras": ["read"],
        },
    },
    {
        "name": "Organisation Manager",
        "description": "Administers organisational structure and location data.",
        "is_system": True,
        "permissions": {
            "organisations": ["read", "update"],
            "locations": ["create", "read", "update"],
            "users": ["read", "update"],
            "cameras": ["read"],
            "incidents": ["read"],
            "reports": ["read", "export"],
        },
    },
    {
        "name": "Read-only Analyst",
        "description": "View-only access for reporting and analytics.",
        "is_system": True,
        "permissions": {
            "cameras": ["read"],
            "incidents": ["read"],
            "notifications": ["read"],
            "locations": ["read"],
            "reports": ["read", "export"],
            "audit_logs": ["read"],
        },
    },
]

# ---------------------------------------------------------------------------
# User seed data  (passwords hashed at runtime)
# ---------------------------------------------------------------------------

USERS_SEED = [
    {
        "email": "admin@vydrax.demo",
        "username": "admin",
        "full_name": "VYDRAX Super Administrator",
        "password": "Admin@123",   # Demo only — see module docstring
        "role_name": "Super Administrator",
        "is_superuser": True,
    },
    {
        "email": "secadmin@vydrax.demo",
        "username": "secadmin",
        "full_name": "Security Administrator Demo",
        "password": "Demo@456",
        "role_name": "Security Administrator",
        "is_superuser": False,
    },
    {
        "email": "operator@vydrax.demo",
        "username": "operator",
        "full_name": "Surveillance Operator Demo",
        "password": "Demo@456",
        "role_name": "Surveillance Operator",
        "is_superuser": False,
    },
    {
        "email": "emergency@vydrax.demo",
        "username": "emergency",
        "full_name": "Emergency Response Operator Demo",
        "password": "Demo@456",
        "role_name": "Emergency Response Operator",
        "is_superuser": False,
    },
    {
        "email": "manager@vydrax.demo",
        "username": "manager",
        "full_name": "Organisation Manager Demo",
        "password": "Demo@456",
        "role_name": "Organisation Manager",
        "is_superuser": False,
    },
    {
        "email": "analyst@vydrax.demo",
        "username": "analyst",
        "full_name": "Read-only Analyst Demo",
        "password": "Demo@456",
        "role_name": "Read-only Analyst",
        "is_superuser": False,
    },
]

# ---------------------------------------------------------------------------
# Location seed data
# ---------------------------------------------------------------------------

LOCATIONS_SEED = [
    {
        "name": "Main Security Operations Centre",
        "description": "Primary command and monitoring hub for all surveillance feeds.",
        "latitude": 19.0760,
        "longitude": 72.8777,
        "location_type": "OPERATIONS_CENTRE",
        "address": "Block A, Premises 1, Mumbai, Maharashtra, India",
    },
    {
        "name": "North Perimeter",
        "description": "Northern boundary fence line and external access points.",
        "latitude": 19.0820,
        "longitude": 72.8820,
        "location_type": "PERIMETER",
        "address": "North Boundary, Premises 1, Mumbai, Maharashtra, India",
    },
    {
        "name": "Parking Structure Alpha",
        "description": "Multi-level parking facility with vehicle access control.",
        "latitude": 19.0740,
        "longitude": 72.8750,
        "location_type": "PARKING",
        "address": "Parking Block, Premises 1, Mumbai, Maharashtra, India",
    },
]

# ---------------------------------------------------------------------------
# Camera seed data
# ---------------------------------------------------------------------------

CAMERAS_SEED = [
    # Main Security Operations Centre
    {
        "name": "Entrance Gate 1",
        "description": "Primary vehicle and pedestrian entry point.",
        "location_index": 0,
        "camera_type": CameraType.IP,
        "stream_url": "rtsp://demo:demo@192.168.1.10:554/stream1",
        "status": CameraStatus.ONLINE,
        "resolution": "1920x1080",
        "fps": 30,
        "is_recording": True,
    },
    {
        "name": "Server Room",
        "description": "Internal fixed camera covering server racks and UPS.",
        "location_index": 0,
        "camera_type": CameraType.IP,
        "stream_url": "rtsp://demo:demo@192.168.1.11:554/stream1",
        "status": CameraStatus.ONLINE,
        "resolution": "1920x1080",
        "fps": 15,
        "is_recording": True,
    },
    {
        "name": "Lobby East",
        "description": "Wide-angle view of the eastern lobby waiting area.",
        "location_index": 0,
        "camera_type": CameraType.RTSP,
        "stream_url": "rtsp://demo:demo@192.168.1.12:554/live",
        "status": CameraStatus.ONLINE,
        "resolution": "2560x1440",
        "fps": 25,
        "is_recording": True,
    },
    # North Perimeter
    {
        "name": "Perimeter Fence North-01",
        "description": "Covers 100 m stretch of northern chain-link fence.",
        "location_index": 1,
        "camera_type": CameraType.IP,
        "stream_url": "rtsp://demo:demo@192.168.2.10:554/stream1",
        "status": CameraStatus.ONLINE,
        "resolution": "1920x1080",
        "fps": 20,
        "is_recording": True,
    },
    {
        "name": "Perimeter Fence North-02",
        "description": "Eastern segment of northern perimeter.",
        "location_index": 1,
        "camera_type": CameraType.IP,
        "stream_url": "rtsp://demo:demo@192.168.2.11:554/stream1",
        "status": CameraStatus.OFFLINE,
        "resolution": "1920x1080",
        "fps": 20,
        "is_recording": False,
    },
    {
        "name": "Guard Post Alpha",
        "description": "Guard booth at the northern service gate.",
        "location_index": 1,
        "camera_type": CameraType.RTSP,
        "stream_url": "rtsp://demo:demo@192.168.2.12:554/live",
        "status": CameraStatus.MAINTENANCE,
        "resolution": "1280x720",
        "fps": 15,
        "is_recording": False,
    },
    # Parking Structure Alpha
    {
        "name": "Parking Level 1 — Entry",
        "description": "Entry ramp camera for ground-floor parking bay.",
        "location_index": 2,
        "camera_type": CameraType.IP,
        "stream_url": "rtsp://demo:demo@192.168.3.10:554/stream1",
        "status": CameraStatus.ONLINE,
        "resolution": "1920x1080",
        "fps": 15,
        "is_recording": True,
    },
    {
        "name": "Parking Level 2 — Overview",
        "description": "Pan-tilt camera covering the full second-floor bay.",
        "location_index": 2,
        "camera_type": CameraType.FILE,
        "stream_url": None,
        "status": CameraStatus.OFFLINE,
        "resolution": "1920x1080",
        "fps": 10,
        "is_recording": False,
    },
]

# ---------------------------------------------------------------------------
# Emergency contacts seed data
# ---------------------------------------------------------------------------

EMERGENCY_CONTACTS_SEED = [
    {
        "name": "Mumbai Police Control Room",
        "role": "Law Enforcement",
        "phone": "100",
        "service_type": EmergencyServiceType.POLICE,
        "priority": 1,
        "notes": "24x7 city-wide police dispatch.",
    },
    {
        "name": "Ambulance Service",
        "role": "Medical Emergency",
        "phone": "108",
        "service_type": EmergencyServiceType.AMBULANCE,
        "priority": 1,
        "notes": "State emergency ambulance network.",
    },
    {
        "name": "Fire Brigade Control",
        "role": "Fire & Rescue",
        "phone": "101",
        "service_type": EmergencyServiceType.FIRE,
        "priority": 1,
        "notes": "Mumbai Fire Brigade dispatch.",
    },
    {
        "name": "On-site Security Manager",
        "role": "Internal Security Lead",
        "phone": "+91-22-4000-0101",
        "service_type": EmergencyServiceType.ORGANISATION,
        "priority": 2,
        "notes": "Internal escalation contact. Available 06:00–22:00 IST.",
    },
    {
        "name": "National Emergency Helpline",
        "role": "General Emergency",
        "phone": "112",
        "service_type": EmergencyServiceType.GENERAL_EMERGENCY,
        "priority": 3,
        "notes": "Single national emergency number for all services.",
    },
]

# ---------------------------------------------------------------------------
# System settings seed data
# ---------------------------------------------------------------------------

SYSTEM_SETTINGS_SEED = [
    {
        "key": "detection.confidence_threshold",
        "value": "0.65",
        "value_type": "float",
        "category": "detection",
        "description": "Minimum AI confidence score (0–1) required to raise an incident.",
    },
    {
        "key": "detection.frame_sample_rate",
        "value": "5",
        "value_type": "int",
        "category": "detection",
        "description": "Process every Nth frame from camera streams for AI inference.",
    },
    {
        "key": "alert.email_enabled",
        "value": "true",
        "value_type": "bool",
        "category": "alert",
        "description": "Enable outbound email alert notifications.",
    },
    {
        "key": "alert.sms_enabled",
        "value": "false",
        "value_type": "bool",
        "category": "alert",
        "description": "Enable outbound SMS alert notifications.",
    },
    {
        "key": "alert.dashboard_enabled",
        "value": "true",
        "value_type": "bool",
        "category": "alert",
        "description": "Enable in-app dashboard notifications.",
    },
    {
        "key": "alert.cooldown_minutes",
        "value": "15",
        "value_type": "int",
        "category": "alert",
        "description": "Minimum minutes between repeated alerts for the same camera/category.",
    },
    {
        "key": "retention.incident_days",
        "value": "90",
        "value_type": "int",
        "category": "retention",
        "description": "Days to retain closed incidents before purge.",
    },
    {
        "key": "retention.detection_days",
        "value": "30",
        "value_type": "int",
        "category": "retention",
        "description": "Days to retain raw detection telemetry.",
    },
    {
        "key": "ui.demo_mode",
        "value": "true",
        "value_type": "bool",
        "category": "ui",
        "description": "Display demo-mode banner in the UI.",
    },
    {
        "key": "ui.organisation_name",
        "value": "VYDRAX Demo Operations",
        "value_type": "string",
        "category": "ui",
        "description": "Organisation display name shown in the UI header.",
    },
]

# ---------------------------------------------------------------------------
# Incident categories / severities / verification cycling helpers
# ---------------------------------------------------------------------------

_INCIDENT_POOL = [
    (IncidentCategory.INTRUSION, IncidentSeverity.HIGH, "Unauthorised Entry Detected at Main Gate"),
    (IncidentCategory.FALL_DETECTED, IncidentSeverity.HIGH, "Person Fall Detected in Lobby East"),
    (IncidentCategory.FIRE_SMOKE, IncidentSeverity.CRITICAL, "Smoke Detected in Server Room"),
    (IncidentCategory.VIOLENCE, IncidentSeverity.CRITICAL, "Physical Altercation Detected — North Perimeter"),
    (IncidentCategory.LOITERING, IncidentSeverity.LOW, "Prolonged Loitering — Parking Level 1"),
    (IncidentCategory.CROWD_ANOMALY, IncidentSeverity.MEDIUM, "Unusual Crowd Density at Entrance Gate"),
    (IncidentCategory.SUSPICIOUS_OBJECT, IncidentSeverity.HIGH, "Unattended Bag — Lobby East"),
    (IncidentCategory.UNAUTHORIZED_ACCESS, IncidentSeverity.HIGH, "Badge Tailgating Detected — Server Room"),
    (IncidentCategory.PERIMETER_BREACH, IncidentSeverity.CRITICAL, "Perimeter Breach — North Fence 01"),
    (IncidentCategory.INTRUSION, IncidentSeverity.MEDIUM, "Night-time Movement — Parking Level 2"),
    (IncidentCategory.LOITERING, IncidentSeverity.LOW, "Extended Loitering — Guard Post Alpha"),
    (IncidentCategory.FALL_DETECTED, IncidentSeverity.MEDIUM, "Possible Slip in Parking Entry Ramp"),
    (IncidentCategory.CROWD_ANOMALY, IncidentSeverity.LOW, "Minor Crowd Build-up — Lobby East"),
    (IncidentCategory.SUSPICIOUS_OBJECT, IncidentSeverity.MEDIUM, "Unidentified Object — North Perimeter"),
    (IncidentCategory.UNAUTHORIZED_ACCESS, IncidentSeverity.HIGH, "After-hours Access Attempt — Server Room"),
]

_VERIFICATION_CYCLE = [
    VerificationStatus.CONFIRMED,
    VerificationStatus.PENDING,
    VerificationStatus.FALSE_POSITIVE,
    VerificationStatus.UNDER_REVIEW,
    VerificationStatus.CONFIRMED,
    VerificationStatus.PENDING,
    VerificationStatus.CONFIRMED,
    VerificationStatus.FALSE_POSITIVE,
    VerificationStatus.CONFIRMED,
    VerificationStatus.UNDER_REVIEW,
    VerificationStatus.CONFIRMED,
    VerificationStatus.PENDING,
    VerificationStatus.CONFIRMED,
    VerificationStatus.PENDING,
    VerificationStatus.CONFIRMED,
]

# ---------------------------------------------------------------------------
# Audit log actions / resource types
# ---------------------------------------------------------------------------

_AUDIT_POOL = [
    ("LOGIN", "user"),
    ("CREATE", "camera"),
    ("UPDATE", "camera"),
    ("CREATE", "incident"),
    ("UPDATE", "incident"),
    ("DELETE", "notification"),
    ("LOGIN", "user"),
    ("CREATE", "user"),
    ("UPDATE", "user"),
    ("CREATE", "incident"),
    ("UPDATE", "incident"),
    ("CREATE", "notification"),
    ("UPDATE", "notification"),
    ("DELETE", "incident"),
    ("LOGIN", "user"),
    ("CREATE", "camera"),
    ("UPDATE", "user"),
    ("CREATE", "incident"),
    ("UPDATE", "notification"),
    ("LOGIN", "user"),
]


# ---------------------------------------------------------------------------
# Core seeder
# ---------------------------------------------------------------------------

async def run_seed(db: AsyncSession) -> None:
    """
    Idempotent demo data seeder.

    Checks for existing role records first. If any exist the function
    returns immediately without touching the database, making it safe to
    call on every application startup.

    Parameters
    ----------
    db : AsyncSession
        An open SQLAlchemy async session. The caller is responsible for
        committing or rolling back; this function does NOT commit.
    """
    # ------------------------------------------------------------------
    # Idempotency guard
    # ------------------------------------------------------------------
    role_count: int = (await db.execute(select(func.count()).select_from(Role))).scalar_one()
    if role_count > 0:
        logger.info("Seed data already present — skipping.")
        return

    logger.info("Starting VYDRAX demo data seed…")

    # ------------------------------------------------------------------
    # 1. Roles
    # ------------------------------------------------------------------
    role_map: dict[str, Role] = {}
    for rd in ROLES:
        role = Role(
            name=rd["name"],
            description=rd["description"],
            is_system=rd["is_system"],
            permissions=rd["permissions"],
        )
        db.add(role)
        role_map[rd["name"]] = role

    await db.flush()   # populate role PKs
    logger.info("Seeded %d roles.", len(role_map))

    # ------------------------------------------------------------------
    # 2. Organisation
    # ------------------------------------------------------------------
    org = Organisation(
        name="VYDRAX Demo Operations",
        description="Demo organisation showcasing VYDRAX surveillance capabilities.",
        address="Premise 1, Andheri East",
        city="Mumbai",
        state="Maharashtra",
        country="India",
        phone="+91-22-4000-0100",
        email="demo@vydrax.io",
        settings={"demo": True},
    )
    db.add(org)
    await db.flush()
    logger.info("Seeded organisation: %s", org.name)

    # ------------------------------------------------------------------
    # 3. Locations
    # ------------------------------------------------------------------
    locations: List[Location] = []
    for ld in LOCATIONS_SEED:
        loc = Location(
            name=ld["name"],
            description=ld["description"],
            address=ld["address"],
            latitude=ld["latitude"],
            longitude=ld["longitude"],
            organisation_id=org.id,
            location_type=ld["location_type"],
            is_active=True,
        )
        db.add(loc)
        locations.append(loc)

    await db.flush()
    logger.info("Seeded %d locations.", len(locations))

    # ------------------------------------------------------------------
    # 4. Users  (hashed passwords, one per role)
    # ------------------------------------------------------------------
    user_map: dict[str, User] = {}
    for ud in USERS_SEED:
        user = User(
            email=ud["email"],
            username=ud["username"],
            full_name=ud["full_name"],
            hashed_password=get_password_hash(ud["password"]),
            role_id=role_map[ud["role_name"]].id,
            organisation_id=org.id,
            is_active=True,
            is_superuser=ud["is_superuser"],
        )
        db.add(user)
        user_map[ud["username"]] = user

    await db.flush()
    logger.info("Seeded %d users.", len(user_map))

    # ------------------------------------------------------------------
    # 5. Cameras
    # ------------------------------------------------------------------
    cameras: List[Camera] = []
    for cd in CAMERAS_SEED:
        cam = Camera(
            name=cd["name"],
            description=cd["description"],
            location_id=locations[cd["location_index"]].id,
            camera_type=cd["camera_type"],
            stream_url=cd["stream_url"],
            status=cd["status"],
            resolution=cd["resolution"],
            fps=cd["fps"],
            is_recording=cd["is_recording"],
            last_heartbeat=_now() if cd["status"] == CameraStatus.ONLINE else None,
            configuration={"demo": True},
        )
        db.add(cam)
        cameras.append(cam)

    await db.flush()
    logger.info("Seeded %d cameras.", len(cameras))

    # ------------------------------------------------------------------
    # 6. Emergency contacts
    # ------------------------------------------------------------------
    for ec in EMERGENCY_CONTACTS_SEED:
        contact = EmergencyContact(
            name=ec["name"],
            role=ec["role"],
            phone=ec["phone"],
            service_type=ec["service_type"],
            priority=ec["priority"],
            notes=ec["notes"],
            organisation_id=org.id,
            is_active=True,
        )
        db.add(contact)

    await db.flush()
    logger.info("Seeded %d emergency contacts.", len(EMERGENCY_CONTACTS_SEED))

    # ------------------------------------------------------------------
    # 7. Incidents (15, spread over last 30 days)
    # ------------------------------------------------------------------
    users_list = list(user_map.values())
    incidents: List[Incident] = []

    for idx, (category, severity, title) in enumerate(_INCIDENT_POOL):
        days_offset = (idx * 2) % 30            # 0, 2, 4, … 28
        created = _days_ago(days_offset)
        verification = _VERIFICATION_CYCLE[idx]
        is_resolved = verification == VerificationStatus.CONFIRMED and idx % 3 == 0

        incident = Incident(
            id=generate_incident_id(),
            category=category,
            severity=severity,
            title=title,
            description=f"Demo incident: {title}. Detected by AI surveillance pipeline.",
            camera_id=cameras[idx % len(cameras)].id,
            location_id=locations[idx % len(locations)].id,
            detection_confidence=round(0.65 + (idx % 10) * 0.03, 2),
            detection_data={"frame": idx * 100, "bbox": [100, 200, 300, 400]},
            verification_status=verification,
            assigned_to=users_list[idx % len(users_list)].id,
            is_demo=True,
            created_at=created,
            updated_at=created,
            resolved_at=created + timedelta(hours=random.randint(1, 12)) if is_resolved else None,
            resolution_notes="Reviewed and confirmed as demo incident." if is_resolved else None,
        )
        db.add(incident)
        incidents.append(incident)

    await db.flush()
    logger.info("Seeded %d incidents.", len(incidents))

    # ------------------------------------------------------------------
    # 8. Notifications (10, linked to first 10 incidents)
    # ------------------------------------------------------------------
    channels = [
        NotificationChannel.DASHBOARD,
        NotificationChannel.EMAIL,
        NotificationChannel.SMS,
        NotificationChannel.DASHBOARD,
        NotificationChannel.EMAIL,
        NotificationChannel.DASHBOARD,
        NotificationChannel.SMS,
        NotificationChannel.DASHBOARD,
        NotificationChannel.EMAIL,
        NotificationChannel.DASHBOARD,
    ]
    statuses = [
        NotificationStatus.DELIVERED,
        NotificationStatus.SENT,
        NotificationStatus.QUEUED,
        NotificationStatus.ACKNOWLEDGED,
        NotificationStatus.DELIVERED,
        NotificationStatus.SENT,
        NotificationStatus.QUEUED,
        NotificationStatus.DELIVERED,
        NotificationStatus.ACKNOWLEDGED,
        NotificationStatus.SENT,
    ]

    for n_idx in range(10):
        inc = incidents[n_idx]
        channel = channels[n_idx]
        status = statuses[n_idx]
        sent_at = inc.created_at + timedelta(seconds=30) if status != NotificationStatus.QUEUED else None
        delivered_at = inc.created_at + timedelta(minutes=1) if status in (
            NotificationStatus.DELIVERED, NotificationStatus.ACKNOWLEDGED
        ) else None
        ack_at = inc.created_at + timedelta(minutes=5) if status == NotificationStatus.ACKNOWLEDGED else None

        notif = Notification(
            incident_id=inc.id,
            user_id=users_list[n_idx % len(users_list)].id,
            channel=channel,
            title=f"[ALERT] {inc.title}",
            message=(
                f"Incident detected: {inc.title}. "
                f"Severity: {inc.severity.value}. "
                f"Location: {locations[n_idx % len(locations)].name}. "
                f"Please review immediately."
            ),
            severity=inc.severity.value,
            status=status,
            sent_at=sent_at,
            delivered_at=delivered_at,
            acknowledged_at=ack_at,
            created_at=inc.created_at,
        )
        db.add(notif)

    await db.flush()
    logger.info("Seeded 10 notifications.")

    # ------------------------------------------------------------------
    # 9. System settings
    # ------------------------------------------------------------------
    admin_user = user_map["admin"]
    for sd in SYSTEM_SETTINGS_SEED:
        setting = SystemSetting(
            key=sd["key"],
            value=sd["value"],
            value_type=sd["value_type"],
            category=sd["category"],
            description=sd["description"],
            is_sensitive=False,
            updated_by=admin_user.id,
        )
        db.add(setting)

    await db.flush()
    logger.info("Seeded %d system settings.", len(SYSTEM_SETTINGS_SEED))

    # ------------------------------------------------------------------
    # 10. Audit logs (20)
    # ------------------------------------------------------------------
    for a_idx, (action, resource_type) in enumerate(_AUDIT_POOL):
        actor = users_list[a_idx % len(users_list)]
        # Pick a plausible resource_id
        if resource_type == "camera":
            res_id = cameras[a_idx % len(cameras)].id
        elif resource_type == "incident":
            res_id = incidents[a_idx % len(incidents)].id
        elif resource_type == "notification" and a_idx < 10:
            # reference incidents as notification proxy since IDs are UUIDs
            res_id = incidents[a_idx % len(incidents)].id
        else:
            res_id = actor.id

        audit = AuditLog(
            user_id=actor.id,
            action=action,
            resource_type=resource_type,
            resource_id=res_id,
            details={
                "demo": True,
                "description": f"Demo {action.lower()} on {resource_type}",
            },
            ip_address="127.0.0.1",
            user_agent="VYDRAX/seed-service",
            created_at=_days_ago(a_idx % 30),
        )
        db.add(audit)

    await db.flush()
    logger.info("Seeded %d audit log entries.", len(_AUDIT_POOL))

    # ------------------------------------------------------------------
    # Commit
    # ------------------------------------------------------------------
    await db.commit()
    logger.info("VYDRAX demo seed complete.")


# ---------------------------------------------------------------------------
# Standalone entry point
# ---------------------------------------------------------------------------

async def main() -> None:
    """
    Standalone runner — creates its own database session.

    Usage::

        python -m app.services.seed_service

    or::

        import asyncio
        from app.services.seed_service import main
        asyncio.run(main())
    """
    async with AsyncSessionLocal() as session:
        await run_seed(session)


if __name__ == "__main__":
    import asyncio

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
    )
    asyncio.run(main())
