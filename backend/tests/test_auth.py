from fastapi.testclient import TestClient

from app.core.security import ACCESS_TOKEN_COOKIE_NAME
from app.models.employee import Employee
from tests.conftest import TEST_USER_PASSWORD, TEST_USER_USERNAME


def test_login_success_sets_httponly_cookie_and_hides_password(
    client: TestClient,
    test_user: Employee,
) -> None:
    resp = client.post(
        "/api/auth/login",
        json={"username": f"  {TEST_USER_USERNAME.upper()}  ", "password": TEST_USER_PASSWORD},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == test_user.id
    assert data["username"] == TEST_USER_USERNAME
    assert data["name"] == "Test User"
    assert data["is_admin"] is False
    assert "password" not in data
    assert "password_hash" not in data

    set_cookie = resp.headers.get("set-cookie", "").lower()
    assert f"{ACCESS_TOKEN_COOKIE_NAME}=" in set_cookie
    assert "httponly" in set_cookie

    me_resp = client.get("/api/auth/me")
    assert me_resp.status_code == 200
    assert me_resp.json()["username"] == TEST_USER_USERNAME
    assert "password_hash" not in me_resp.json()


def test_login_wrong_password_and_unknown_user_return_401(
    client: TestClient,
    test_user: Employee,
) -> None:
    wrong_pw = client.post(
        "/api/auth/login",
        json={"username": test_user.username, "password": "wrong-password"},
    )
    assert wrong_pw.status_code == 401
    assert wrong_pw.json() == {"detail": "Invalid username or password."}

    unknown = client.post(
        "/api/auth/login",
        json={"username": "nobody", "password": TEST_USER_PASSWORD},
    )
    assert unknown.status_code == 401
    assert unknown.json() == {"detail": "Invalid username or password."}


def test_logout_clears_session_cookie(auth_client: TestClient) -> None:
    assert auth_client.get("/api/auth/me").status_code == 200

    logout_resp = auth_client.post("/api/auth/logout")
    assert logout_resp.status_code == 200

    assert auth_client.get("/api/auth/me").status_code == 401


def test_all_protected_apis_return_401_without_login(client: TestClient) -> None:
    checks = [
        ("GET", "/api/auth/me"),
        ("POST", "/api/auth/change-password"),
        ("GET", "/api/companies"),
        ("POST", "/api/companies"),
        ("PATCH", "/api/companies/1"),
        ("GET", "/api/dashboard"),
        ("GET", "/api/dashboard/me"),
        ("GET", "/api/notifications"),
        ("GET", "/api/notifications/unread-count"),
        ("POST", "/api/notifications/read-all"),
        ("PATCH", "/api/notifications/1/read"),
        ("GET", "/api/progress"),
        ("GET", "/api/employees"),
        ("GET", "/api/employees/1"),
        ("POST", "/api/employees"),
        ("POST", "/api/employees/1/alert"),
        ("POST", "/api/employees/1/reset-password"),
        ("GET", "/api/projects"),
        ("GET", "/api/projects/1"),
        ("POST", "/api/projects"),
        ("PATCH", "/api/projects/1"),
        ("DELETE", "/api/projects/1"),
        ("GET", "/api/projects/1/tasks"),
        ("GET", "/api/tasks"),
        ("GET", "/api/tasks/1"),
        ("POST", "/api/tasks"),
        ("PATCH", "/api/tasks/1"),
        ("DELETE", "/api/tasks/1"),
        ("POST", "/api/tasks/1/remind"),
    ]
    for method, path in checks:
        resp = client.request(method, path)
        assert resp.status_code == 401, f"Expected 401 for {method} {path}, got {resp.status_code}"
