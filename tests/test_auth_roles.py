def test_public_portal_and_admin_dashboard_protection(client, app):
    anonymous = app.test_client()
    assert anonymous.get("/").status_code == 200
    response = anonymous.get("/admin/dashboard")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/admin/login")
    assert anonymous.get("/api/overview").status_code == 401


def test_admin_login_and_dashboard(client):
    browser = client.application.test_client()
    response = browser.post("/api/admin-login", json={
        "username": "admin",
        "password": "test-admin-password",
    })
    assert response.status_code == 200
    assert response.json["redirect"] == "/admin/dashboard"
    assert browser.get("/admin/dashboard").status_code == 200


def test_client_login_is_public_and_records_attempt(client, app):
    browser_client = app.test_client()
    assert browser_client.get("/client/login").status_code == 200
    response = browser_client.post("/api/lab-login", json={
        "username": "demo-user",
        "password": "not-a-real-password",
    })
    assert response.status_code == 401
    assert response.json["result"] == "DENIED"


def test_wrong_admin_password_is_rejected(client, app):
    browser = app.test_client()
    response = browser.post("/api/admin-login", json={
        "username": "admin",
        "password": "wrong-password",
    })
    assert response.status_code == 401


def test_client_success_has_client_only_access(app):
    browser = app.test_client()
    response = browser.post("/api/lab-login", json={"username": "client", "password": "test-client-password"})
    assert response.status_code == 200
    assert response.json["redirect"] == "/client/dashboard"
    assert browser.get("/client/dashboard").status_code == 200
    assert browser.get("/api/client/me").json["role"] == "client"
    assert browser.get("/api/overview").status_code == 401
    assert browser.get("/admin/dashboard").status_code == 302


def test_client_failed_login_is_logged_and_threshold_blocks(app):
    browser = app.test_client()
    for _ in range(5):
        response = browser.post("/api/lab-login", json={"username": "attacker", "password": "wrong"})
    assert response.status_code == 429
    from app.database import get_db
    db = get_db(app.config["DATABASE_PATH"])
    assert db.execute("SELECT COUNT(*) FROM attack_attempts").fetchone()[0] == 5
    assert db.execute("SELECT COUNT(*) FROM blocked_ips WHERE active=1").fetchone()[0] == 1
    db.close()


def test_admin_sees_client_activity_from_separate_browser_sessions(app):
    admin_browser = app.test_client()
    client_browser = app.test_client()
    admin_login = admin_browser.post("/api/admin-login", json={
        "username": "admin", "password": "test-admin-password"
    })
    assert admin_login.status_code == 200
    client_login = client_browser.post("/api/lab-login", json={
        "username": "client", "password": "test-client-password"
    })
    assert client_login.status_code == 200
    assert client_browser.get("/client/dashboard").status_code == 200
    assert admin_browser.get("/admin/dashboard").status_code == 200
    events = admin_browser.get("/api/events").get_json()
    assert any(event["event_type"] == "client_login_success" for event in events)
    assert client_browser.get("/api/overview").status_code == 401

