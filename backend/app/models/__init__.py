"""
VYDRAX Data Models Registry
Import all models so that SQLAlchemy can resolve relationships and metadata.
"""

from app.database.session import Base
from app.models.user import Role, User
from app.models.organisation import Organisation, Location
from app.models.camera import Camera, CameraStream, RestrictedZone, CameraType, CameraStatus
from app.models.incident import (
    Incident,
    IncidentNote,
    IncidentAssignment,
    ResponseAction,
    IncidentCategory,
    IncidentSeverity,
    VerificationStatus,
    generate_incident_id,
)
from app.models.detection import Detection, ModelRegistry, DetectionType
from app.models.notification import (
    Notification,
    NotificationRecipient,
    NotificationChannel,
    NotificationStatus,
)
from app.models.emergency import EmergencyContact, EmergencyServiceType
from app.models.chatbot import ChatConversation, ChatMessage, ChatRole
from app.models.audit import AuditLog, SystemSetting
from app.models.video import Video, VideoProcessingStatus

__all__ = [
    "Base",
    "Role",
    "User",
    "Organisation",
    "Location",
    "Camera",
    "CameraStream",
    "RestrictedZone",
    "CameraType",
    "CameraStatus",
    "Incident",
    "IncidentNote",
    "IncidentAssignment",
    "ResponseAction",
    "IncidentCategory",
    "IncidentSeverity",
    "VerificationStatus",
    "generate_incident_id",
    "Detection",
    "ModelRegistry",
    "DetectionType",
    "Notification",
    "NotificationRecipient",
    "NotificationChannel",
    "NotificationStatus",
    "EmergencyContact",
    "EmergencyServiceType",
    "ChatConversation",
    "ChatMessage",
    "ChatRole",
    "AuditLog",
    "SystemSetting",
    "Video",
    "VideoProcessingStatus",
]
