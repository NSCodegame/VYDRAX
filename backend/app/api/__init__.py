"""
VYDRAX API Router — aggregates all domain sub-routers.
Each import is guarded so the app starts cleanly even when
route modules have not been implemented yet.
"""
import logging
from fastapi import APIRouter

logger = logging.getLogger("vydrax.api")

api_router = APIRouter()

# Auth
try:
    from app.api.routes.auth import router as auth_router
    api_router.include_router(auth_router, prefix="/auth", tags=["Authentication"])
except ImportError:
    logger.debug("Auth router not yet available")

# Dashboard
try:
    from app.api.routes.dashboard import router as dashboard_router
    api_router.include_router(dashboard_router, prefix="/dashboard", tags=["Dashboard"])
except ImportError:
    logger.debug("Dashboard router not yet available")

# Cameras
try:
    from app.api.routes.cameras import router as cameras_router
    api_router.include_router(cameras_router, prefix="/cameras", tags=["Cameras"])
except ImportError:
    logger.debug("Cameras router not yet available")

# Locations
try:
    from app.api.routes.locations import router as locations_router
    api_router.include_router(locations_router, prefix="/locations", tags=["Locations"])
except ImportError:
    logger.debug("Locations router not yet available")

# Videos
try:
    from app.api.routes.videos import router as videos_router
    api_router.include_router(videos_router, prefix="/videos", tags=["Videos"])
except ImportError:
    logger.debug("Videos router not yet available")

# Incidents
try:
    from app.api.routes.incidents import router as incidents_router
    api_router.include_router(incidents_router, prefix="/incidents", tags=["Incidents"])
except ImportError:
    logger.debug("Incidents router not yet available")

# Notifications
try:
    from app.api.routes.notifications import router as notifications_router
    api_router.include_router(notifications_router, prefix="/notifications", tags=["Notifications"])
except ImportError:
    logger.debug("Notifications router not yet available")

# Emergency
try:
    from app.api.routes.emergency import router as emergency_router
    api_router.include_router(emergency_router, prefix="/emergency", tags=["Emergency Response"])
except ImportError:
    logger.debug("Emergency router not yet available")

# Chatbot / Assistant
try:
    from app.api.routes.chatbot import router as chatbot_router
    api_router.include_router(chatbot_router, prefix="/assistant", tags=["AI Assistant"])
except ImportError:
    logger.debug("Chatbot router not yet available")

# Reports
try:
    from app.api.routes.reports import router as reports_router
    api_router.include_router(reports_router, prefix="/reports", tags=["Reports"])
except ImportError:
    logger.debug("Reports router not yet available")

# Admin
try:
    from app.api.routes.admin import router as admin_router
    api_router.include_router(admin_router, prefix="/admin", tags=["Administration"])
except ImportError:
    logger.debug("Admin router not yet available")
