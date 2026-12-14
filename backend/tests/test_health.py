"""Basic health, configuration, and JSON error handling tests."""

from app import create_app


def test_health_endpoint_returns_live_ok_json(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.is_json

    data = response.get_json()
    assert data["status"] == "ok"
    assert data["service"] == "poshan-verify-backend"
    assert data["environment"] == "testing"
    assert data["database"] == "connected"
    assert isinstance(data["timestamp"], str) and len(data["timestamp"]) > 0


def test_unknown_route_returns_consistent_json_404(client):
    response = client.get("/api/does-not-exist")

    assert response.status_code == 404
    assert response.is_json

    data = response.get_json()
    assert "error" in data
    assert data["error"]["status"] == 404
    assert data["error"]["code"] == "not_found"
    assert isinstance(data["error"]["message"], str)


def test_wrong_method_returns_consistent_json_405(client):
    response = client.post("/api/health")

    assert response.status_code == 405
    assert response.is_json

    data = response.get_json()
    assert "error" in data
    assert data["error"]["status"] == 405
    assert data["error"]["code"] == "method_not_allowed"


def test_app_factory_supports_testing_environment():
    test_app = create_app(config_name="testing")

    assert test_app.config["TESTING"] is True
    assert test_app.config["ENVIRONMENT_NAME"] == "testing"
    assert test_app.config["SQLALCHEMY_DATABASE_URI"] == "sqlite:///:memory:"
