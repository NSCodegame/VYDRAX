"""VYDRAX AI Surveillance Platform - Pydantic v2 Schemas.

All schemas for request validation, data serialization, and API contracts.
"""

from app.schemas.admin import (
    AuditLogListResponse,
    AuditLogResponse,
    RoleCreate,
    RoleResponse,
    RoleUpdate,
    SystemSettingResponse,
    SystemSettingUpdate,
)
from app.schemas.auth import (
    LoginRequest,
    LogoutResponse,
    PasswordChangeRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    RegisterRequest,
    TokenResponse,
    UserMeResponse,
)
from app.schemas.camera import (
    CameraBase,
    CameraConnectRequest,
    CameraCreate,
    CameraListResponse,
    CameraResponse,
    CameraStatus,
    CameraType,
    CameraUpdate,
    LocationCreate,
    LocationUpdate,
    LocationResponse,
    RestrictedZoneCreate,
    RestrictedZoneResponse,
)
from app.schemas.chatbot import (
    ChatMessageResponse,
    ChatRequest,
    ChatResponse,
    ConversationListResponse,
    ConversationResponse,
)
from app.schemas.dashboard import (
    AnalyticsResponse,
    CategoryCount,
    DashboardAnalytics,
    DashboardOverview,
    DashboardOverviewResponse,
    SeverityCount,
    SystemHealthResponse,
    TimeSeriesPoint,
)
from app.schemas.detection import (
    DetectionResult,
    ModelStatusResponse,
    VideoAnalysisRequest,
    VideoAnalysisResponse,
)
from app.schemas.emergency import (
    EmergencyActionRequest,
    EmergencyActionResponse,
    EmergencyActionType,
    EmergencyContactBase,
    EmergencyContactCreate,
    EmergencyContactListResponse,
    EmergencyContactResponse,
    EmergencyContactType,
    EmergencyContactUpdate,
)
from app.schemas.incident import (
    IncidentAssignRequest,
    IncidentBase,
    IncidentCategory,
    IncidentCreate,
    IncidentDetailResponse,
    IncidentEscalateRequest,
    IncidentFilterParams,
    IncidentListResponse,
    IncidentNoteCreate,
    IncidentNoteResponse,
    IncidentResolveRequest,
    IncidentResponse,
    IncidentSeverity,
    IncidentStatus,
    IncidentUpdate,
    IncidentVerificationStatus,
    IncidentVerifyRequest,
    ResponseActionCreate,
    ResponseActionResponse,
    VerificationStatus,
)
from app.schemas.location import (
    LocationBase,
    LocationListResponse,
)
from app.schemas.notification import (
    AcknowledgeRequest,
    NotificationBase,
    NotificationChannel,
    NotificationCreate,
    NotificationListResponse,
    NotificationResponse,
    NotificationStatus,
    NotificationTestRequest,
    UnreadCountResponse,
)
from app.schemas.organisation import (
    OrganisationBase,
    OrganisationCreate,
    OrganisationListResponse,
    OrganisationResponse,
    OrganisationUpdate,
)
from app.schemas.report import (
    AfterActionReport,
    ReportRequest,
    ReportSummary,
)
from app.schemas.user import (
    UserBase,
    UserCreate,
    UserListResponse,
    UserResponse,
    UserUpdate,
)
from app.schemas.video import (
    VideoAnalysisResult,
    VideoListResponse,
    VideoResponse,
    VideoStatusResponse,
    VideoUploadResponse,
)
from app.schemas.zone import (
    RestrictedZoneBase,
    RestrictedZoneListResponse,
    RestrictedZoneUpdate,
)

__all__ = [
    # Auth
    "LoginRequest",
    "TokenResponse",
    "UserMeResponse",
    "RegisterRequest",
    "PasswordResetRequest",
    "PasswordResetConfirm",
    "PasswordChangeRequest",
    "LogoutResponse",
    # User
    "UserBase",
    "UserCreate",
    "UserUpdate",
    "UserResponse",
    "UserListResponse",
    # Camera
    "CameraType",
    "CameraStatus",
    "CameraBase",
    "CameraCreate",
    "CameraUpdate",
    "CameraResponse",
    "CameraListResponse",
    "CameraConnectRequest",
    # RestrictedZone
    "RestrictedZoneBase",
    "RestrictedZoneCreate",
    "RestrictedZoneUpdate",
    "RestrictedZoneResponse",
    "RestrictedZoneListResponse",
    # Location
    "LocationBase",
    "LocationCreate",
    "LocationUpdate",
    "LocationResponse",
    "LocationListResponse",
    # Incident
    "IncidentCategory",
    "IncidentSeverity",
    "VerificationStatus",
    "IncidentVerificationStatus",
    "IncidentStatus",
    "IncidentBase",
    "IncidentCreate",
    "IncidentUpdate",
    "IncidentResponse",
    "IncidentDetailResponse",
    "IncidentListResponse",
    "IncidentNoteCreate",
    "IncidentNoteResponse",
    "ResponseActionCreate",
    "ResponseActionResponse",
    "IncidentVerifyRequest",
    "IncidentAssignRequest",
    "IncidentEscalateRequest",
    "IncidentResolveRequest",
    "IncidentFilterParams",
    # Notification
    "NotificationChannel",
    "NotificationStatus",
    "NotificationBase",
    "NotificationCreate",
    "NotificationResponse",
    "NotificationListResponse",
    "NotificationTestRequest",
    "AcknowledgeRequest",
    "UnreadCountResponse",
    # Emergency
    "EmergencyContactType",
    "EmergencyActionType",
    "EmergencyContactBase",
    "EmergencyContactCreate",
    "EmergencyContactUpdate",
    "EmergencyContactResponse",
    "EmergencyContactListResponse",
    "EmergencyActionRequest",
    "EmergencyActionResponse",
    # Detection
    "DetectionResult",
    "VideoAnalysisRequest",
    "VideoAnalysisResponse",
    "ModelStatusResponse",
    # Dashboard
    "DashboardOverview",
    "DashboardAnalytics",
    "SystemHealthResponse",
    "DashboardOverviewResponse",
    "AnalyticsResponse",
    "TimeSeriesPoint",
    "SeverityCount",
    "CategoryCount",
    # Chatbot
    "ChatRequest",
    "ChatResponse",
    "ChatMessageResponse",
    "ConversationResponse",
    "ConversationListResponse",
    # Admin
    "AuditLogResponse",
    "AuditLogListResponse",
    "SystemSettingResponse",
    "SystemSettingUpdate",
    "RoleResponse",
    "RoleCreate",
    "RoleUpdate",
    # Report
    "ReportRequest",
    "ReportSummary",
    "AfterActionReport",
    # Video
    "VideoUploadResponse",
    "VideoStatusResponse",
    "VideoAnalysisResult",
    "VideoListResponse",
    "VideoResponse",
    # Organisation
    "OrganisationBase",
    "OrganisationCreate",
    "OrganisationUpdate",
    "OrganisationResponse",
    "OrganisationListResponse",
]
