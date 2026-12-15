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

    # Configurable Layer 1 illustrative verification thresholds (not official WHO/GoI standards).
    QUALITY_MIN_RECORDS = int(os.getenv("QUALITY_MIN_RECORDS", "10"))
    QUALITY_ROUNDING_THRESHOLD_PCT = float(os.getenv("QUALITY_ROUNDING_THRESHOLD_PCT", "40.0"))
    QUALITY_REPETITION_THRESHOLD_PCT = float(os.getenv("QUALITY_REPETITION_THRESHOLD_PCT", "30.0"))
    QUALITY_MISSING_THRESHOLD_PCT = float(os.getenv("QUALITY_MISSING_THRESHOLD_PCT", "10.0"))
    QUALITY_PEER_MAD_Z_THRESHOLD = float(os.getenv("QUALITY_PEER_MAD_Z_THRESHOLD", "4.0"))
    QUALITY_MIN_WEIGHT_STD_KG = float(os.getenv("QUALITY_MIN_WEIGHT_STD_KG", "1.70"))
    QUALITY_SCALE_SHIFT_THRESHOLD_KG = float(os.getenv("QUALITY_SCALE_SHIFT_THRESHOLD_KG", "0.28"))
    QUALITY_MIN_MAD_PCT = float(os.getenv("QUALITY_MIN_MAD_PCT", "1.5"))
    QUALITY_MIN_MAD_KG = float(os.getenv("QUALITY_MIN_MAD_KG", "0.08"))
    QUALITY_WHO_IMPLAUSIBLE_PCT = float(os.getenv("QUALITY_WHO_IMPLAUSIBLE_PCT", "5.0"))
    QUALITY_MIN_WHZ_STD = float(os.getenv("QUALITY_MIN_WHZ_STD", "0.65"))
    QUALITY_MAX_WHZ_STD = float(os.getenv("QUALITY_MAX_WHZ_STD", "1.55"))

    # Prototype RBAC (synthetic demo only, non-personal passcodes) & configurable escalation SLA
    RBAC_ENABLED = True
    ALLOW_HEADER_ROLE_AUTH = True
    PROTOTYPE_ROLE_PASSCODES = {
        "AWW": "demo-aww",
        "SUPERVISOR": "demo-sup",
        "HEALTHCARE": "demo-hc",
        "CDPO": "demo-cdpo",
    }
    ESCALATION_GRACE_DAYS = int(os.getenv("ESCALATION_GRACE_DAYS", "0"))
    ESCALATION_TARGET_ROLE = os.getenv("ESCALATION_TARGET_ROLE", "CDPO")
    ENABLE_BACKGROUND_ESCALATION = False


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
