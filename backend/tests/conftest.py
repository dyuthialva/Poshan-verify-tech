"""Shared pytest fixtures for the Poshan Verify backend."""

import pytest

from app import create_app


@pytest.fixture()
def app():
    """Create an isolated testing Flask app with in-memory SQLite."""
    flask_app = create_app(config_name="testing")
    yield flask_app


@pytest.fixture()
def client(app):
    """Provide a Flask test client bound to the testing app."""
    return app.test_client()
