import pytest
from app import create_app

@pytest.fixture
def app(tmp_path):
    return create_app({
        "TESTING": True,
        "DATABASE_PATH": str(tmp_path / "test.db"),
        "FAILED_THRESHOLD": 5,
        "WINDOW_SECONDS": 60,
        "LOG_PATHS": {},
        "SECRET_KEY": "test",
        "ADMIN_USERNAME": "admin",
        "ADMIN_PASSWORD": "test-admin-password",
        "CLIENT_USERNAME": "client",
        "CLIENT_PASSWORD": "test-client-password",
    })

@pytest.fixture
def client(app):
    test_client = app.test_client()
    # Existing SOC API tests run as an authenticated administrator.
    test_client.post("/api/admin-login", json={
        "username": "admin",
        "password": "test-admin-password",
    })
    return test_client
