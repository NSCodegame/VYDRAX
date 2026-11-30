"""
VYDRAX Platform — FastAPI Application Entry Point
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
import logging
import os

from app.core.config import settings
from app.database.session import init_db

logger = logging.getLogger("vydrax")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("VYDRAX Platform starting...")
    await init_db()
    # Try to run seed data
    try:
        from app.services.seed_service import run_seed
        from app.database.session import AsyncSessionLocal
        async with AsyncSessionLocal() as db:
            await run_seed(db)
    except ImportError:
        logger.info("Seed service not yet available — skipping seed on startup")
    except Exception as e:
        logger.warning(f"Seed data check failed: {e}")

    # Try to start background worker (APScheduler)
    try:
        from app.workers.video_worker import start_scheduler
        start_scheduler()
    except ImportError:
        logger.info("Video worker not yet available — skipping scheduler startup")
    except Exception as e:
        logger.warning(f"Scheduler startup failed: {e}")

    logger.info("VYDRAX Platform ready.")
    yield
    # Shutdown
    try:
        from app.workers.video_worker import stop_scheduler
        stop_scheduler()
    except Exception:
        pass
    logger.info("VYDRAX Platform shut down.")


def create_app() -> FastAPI:
    app = FastAPI(
        title="VYDRAX",
        description="AI-Powered Real-Time Tactical Surveillance & Human Safety Intelligence Platform",
        version=settings.VERSION,
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Global exception handlers
    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception):
        logger.exception("Unhandled exception: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An internal server error occurred."},
        )

    # Health endpoint
    @app.get("/health", tags=["Health"])
    async def health_check():
        return {
            "status": "healthy",
            "version": settings.VERSION,
            "app_name": settings.APP_NAME,
            "demo_mode": settings.DEMO_MODE,
        }

    # Mount uploads as static files
    upload_dir = settings.UPLOAD_DIR
    os.makedirs(upload_dir, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=upload_dir), name="uploads")

    # Include API routers — wrapped in try/except so app starts even if
    # individual route modules aren't implemented yet
    try:
        from app.api import api_router
        app.include_router(api_router, prefix="/api")
    except ImportError as e:
        logger.warning("API router not yet available: %s", e)

    # WebSocket
    try:
        from app.api.routes.websocket import router as ws_router
        app.include_router(ws_router)
    except ImportError as e:
        logger.warning("WebSocket router not yet available: %s", e)

    return app


app = create_app()
