"""Environment-based configuration for the Poshan Verify backend."""

import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
INSTANCE_DIR = BACKEND_DIR / "instance"

# Load local .env if present without overriding explicit environment variables.
load_dotenv(BACKEND_DIR / ".env", override=False)


class BaseConfig:
    """Shared base configuration across environments."""

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-locally")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    TRACKER_API_BASE_URL = os.getenv("TRACKER_API_BASE_URL", "")
    ENVIRONMENT_NAME = "base"


class DevelopmentConfig(BaseConfig):
    """Local development configuration using SQLite."""

    DEBUG = True
    ENVIRONMENT_NAME = "development"
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(INSTANCE_DIR / 'poshan_verify.db').as_posix()}",
    )


class TestingConfig(BaseConfig):
    """Isolated test configuration using in-memory SQLite."""

    TESTING = True
    DEBUG = False
    ENVIRONMENT_NAME = "testing"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"


class ProductionConfig(BaseConfig):
    """Production configuration requiring explicit environment settings."""

    DEBUG = False
    ENVIRONMENT_NAME = "production"
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(INSTANCE_DIR / 'poshan_verify.db').as_posix()}",
    )


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
