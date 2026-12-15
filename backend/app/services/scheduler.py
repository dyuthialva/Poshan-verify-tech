"""Lightweight stdlib background escalation timer (disabled in TestingConfig)."""

from __future__ import annotations

import threading


def start_escalation_scheduler(app, interval_seconds: int = 300) -> None:
    """Periodically run idempotent overdue case escalation inside an app context."""
    if app.config.get("TESTING") or not app.config.get("ENABLE_BACKGROUND_ESCALATION", False):
        return
    if getattr(app, "_escalation_timer_started", False):
        return
    app._escalation_timer_started = True

    def _tick():
        try:
            with app.app_context():
                from app.services.workflow import escalate_overdue_cases
                escalate_overdue_cases(trigger_source="Scheduled escalation sweep")
        except Exception as exc:
            app.logger.warning("Background escalation sweep skipped: %s", exc)
        finally:
            t = threading.Timer(interval_seconds, _tick)
            t.daemon = True
            t.start()

    timer = threading.Timer(interval_seconds, _tick)
    timer.daemon = True
    timer.start()
