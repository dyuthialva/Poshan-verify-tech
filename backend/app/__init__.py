"""Flask application factory for Poshan Verify."""

import os

from flask import Flask

from app.config import CONFIG_MAP, INSTANCE_DIR
from app.extensions import db
from app.routes.auth_routes import auth_bp
from app.routes.health_routes import health_bp
from app.routes.mock_tracker_routes import mock_tracker_bp
from app.routes.quality_routes import quality_bp
from app.routes.sync_routes import sync_bp
from app.services.scheduler import start_escalation_scheduler
from app.utils.errors import register_error_handlers


def create_app(config_name: str | None = None, config_overrides: dict | None = None) -> Flask:
    """Create and configure a Flask application instance."""
    resolved_env = (config_name or os.getenv("FLASK_ENV") or "development").lower()
    if resolved_env not in CONFIG_MAP:
        resolved_env = "development"

    app = Flask(__name__, instance_path=str(INSTANCE_DIR), instance_relative_config=True)
    app.config.from_object(CONFIG_MAP[resolved_env])
    if config_overrides:
        app.config.update(config_overrides)

    app.json.sort_keys = False
    INSTANCE_DIR.mkdir(parents=True, exist_ok=True)

    from app.models import workflow  # noqa: F401
    db.init_app(app)

    # Register models and initialize tables for configured SQLite database.
    from app import models  # noqa: F401

    with app.app_context():
        db.create_all()

    from app.routes.workflow import bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(bp)
    app.register_blueprint(health_bp)
    app.register_blueprint(mock_tracker_bp)
    app.register_blueprint(quality_bp)
    app.register_blueprint(sync_bp)
    register_error_handlers(app)
    start_escalation_scheduler(app)

    return app
