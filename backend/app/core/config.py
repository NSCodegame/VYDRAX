"""
VYDRAX Core Configuration
Pydantic Settings management for environment variables and application defaults.
"""

import logging
from typing import List, Union
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger("vydrax.config")

DEV_DEFAULT_SECRET = "insecure-dev-secret-key-change-in-production-vydrax-2025"


class Settings(BaseSettings):
    """VYDRAX Platform Configuration Settings."""

    # Application
    APP_NAME: str = "VYDRAX"
    VERSION: str = "1.0.0"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    DEMO_MODE: bool = True

    # Security
    SECRET_KEY: str = Field(default=DEV_DEFAULT_SECRET)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480  # 8 hours

    # Database & Cache
    DATABASE_URL: str = "sqlite+aiosqlite:///./vydrax.db"
    REDIS_URL: str = "redis://localhost:6379/0"

    # CORS Origins
    CORS_ORIGINS: Union[List[str], str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://localhost:8080",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:8080",
    ]

    # File Uploads
    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_SIZE: int = 500 * 1024 * 1024  # 500 MB in bytes

    # SMTP Settings (Notifications)
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "alerts@vydrax.ai"
    SMTP_USE_TLS: bool = True

    # SMS Settings (Emergency Alert Dispatch)
    SMS_PROVIDER: str = "twilio"
    SMS_API_KEY: str = ""
    SMS_API_SECRET: str = ""
    SMS_FROM_NUMBER: str = ""

    # LLM Settings (Tactical Intelligence & Copilot)
    LLM_PROVIDER: str = "openai"
    LLM_API_KEY: str = ""
    LLM_API_URL: str = "https://api.openai.com/v1"
    LLM_MODEL_NAME: str = "gpt-4o"

    # AI Detection Pipeline
    AI_MODELS_DIR: str = "./models"
    DETECTION_CONFIDENCE_THRESHOLD: float = 0.65
    FRAME_SAMPLE_RATE: int = 5

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            if v.startswith("[") and v.endswith("]"):
                import json
                try:
                    return json.loads(v)
                except Exception:
                    pass
            return [i.strip() for i in v.split(",") if i.strip()]
        return v

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    def __init__(self, **values):
        super().__init__(**values)
        if self.SECRET_KEY == DEV_DEFAULT_SECRET:
            logger.warning(
                "WARNING: [VYDRAX SECURITY] SECRET_KEY is using the insecure development default. "
                "Set a secure SECRET_KEY in your .env file for production deployments."
            )


settings = Settings()
