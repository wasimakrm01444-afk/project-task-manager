import logging
from collections.abc import Generator

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import ACCESS_TOKEN_COOKIE_NAME
from app.main import app
from app.models.employee import Employee
from tests.conftest import (
    ADMIN_USER_PASSWORD,
    ADMIN_USER_USERNAME,
    TEST_USER_PASSWORD,
    TEST_USER_USERNAME,
)


def test_change_password_requires_login(client: TestClient) -> None:
    resp = client.post(
        "/api/auth/change-password",
        json={
            "current_password": "OldPassword1",
            "new_password": "NewPassword1",
            "confirm_password": "NewPassword1",
        },
    )
    assert resp.status_code == 401


def test_change_password_validation_and_wrong_current(
    employee_client: TestClient,
) -> None:
    # Wrong current password.
    wrong = employee_client.post(
        "/api/auth/change-password",
        json={
            "current_password": "WrongPassword123",
            "new_password": "NewStrongPassword1",
            "confirm_password": "NewStrongPassword1",
        },
    )
    assert wrong.status_code == 422
    assert "incorrect" in wrong.json()["detail"].lower()

    # Confirmation mismatch.
    mismatch = employee_client.post(
        "/api/auth/change-password",
        json={
            "current_password": TEST_USER_PASSWORD,
            "new_password": "NewStrongPassword1",
            "confirm_password": "DifferentPassword1",
        },
    )
    assert mismatch.status_code == 422

    # Too short.
    short = employee_client.post(
        "/api/auth/change-password",
        json={
            "current_password": TEST_USER_PASSWORD,
            "new_password": "short",
            "confirm_password": "short",
        },
    )
    assert short.status_code == 422

    # Same as current password.
    same = employee_client.post(
        "/api/auth/change-password",
        json={
            "current_password": TEST_USER_PASSWORD,
            "new_password": TEST_USER_PASSWORD,
            "confirm_password": TEST_USER_PASSWORD,
        },
    )
    assert same.status_code == 422


def test_change_password_revokes_old_sessions_and_updates_cookie(
    db_session: Session,
    test_user: Employee,
) -> None:
    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as old_session, TestClient(app) as current_session:
            assert old_session.post(
                "/api/auth/login",
                json={"username": TEST_USER_USERNAME, "password": TEST_USER_PASSWORD},
            ).status_code == 200
            assert current_session.post(
                "/api/auth/login",
                json={"username": TEST_USER_USERNAME, "password": TEST_USER_PASSWORD},
            ).status_code == 200

            old_cookie = old_session.cookies.get(ACCESS_TOKEN_COOKIE_NAME)
            assert old_cookie

            resp = current_session.post(
                "/api/auth/change-password",
                json={
                    "current_password": TEST_USER_PASSWORD,
                    "new_password": "BrandNewPassword123",
                    "confirm_password": "BrandNewPassword123",
                },
            )
            assert resp.status_code == 200
            body = resp.json()
            assert body["must_change_password"] is False
            assert "password" not in body
            assert "password_hash" not in body
            assert "token_version" not in body

            # Current session received a fresh cookie and keeps working.
            assert current_session.get("/api/auth/me").status_code == 200
            assert current_session.get("/api/dashboard/me").status_code == 200

            # Old session is immediately rejected because token_version changed.
            assert old_session.get("/api/auth/me").status_code == 401
            assert old_session.get("/api/dashboard/me").status_code == 401

            # Old password no longer logs in; new password succeeds.
            assert old_session.post(
                "/api/auth/login",
                json={"username": TEST_USER_USERNAME, "password": TEST_USER_PASSWORD},
            ).status_code == 401
            assert old_session.post(
                "/api/auth/login",
                json={"username": TEST_USER_USERNAME, "password": "BrandNewPassword123"},
            ).status_code == 200
    finally:
        app.dependency_overrides.clear()


def test_reset_password_permissions_and_errors(
    employee_client: TestClient,
    auth_client: TestClient,
    admin_user: Employee,
    test_user: Employee,
) -> None:
    with TestClient(app) as unauth_client:
        assert unauth_client.post(f"/api/employees/{test_user.id}/reset-password").status_code == 401
    assert employee_client.post(f"/api/employees/{test_user.id}/reset-password").status_code == 403
    assert auth_client.post("/api/employees/999999/reset-password").status_code == 404

    self_reset = auth_client.post(f"/api/employees/{admin_user.id}/reset-password")
    assert self_reset.status_code == 422


def test_reset_password_ends_sessions_never_logs_and_blocks_until_changed(
    db_session: Session,
    admin_user: Employee,
    test_user: Employee,
    caplog,
) -> None:
    caplog.set_level(logging.DEBUG)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as admin_session, TestClient(app) as emp_session:
            assert admin_session.post(
                "/api/auth/login",
                json={"username": ADMIN_USER_USERNAME, "password": ADMIN_USER_PASSWORD},
            ).status_code == 200
            assert emp_session.post(
                "/api/auth/login",
                json={"username": TEST_USER_USERNAME, "password": TEST_USER_PASSWORD},
            ).status_code == 200

            old_tv = test_user.token_version
            reset_resp = admin_session.post(f"/api/employees/{test_user.id}/reset-password")
            assert reset_resp.status_code == 200
            assert reset_resp.headers.get("cache-control") == "no-store"

            reset_data = reset_resp.json()
            temp_pw = reset_data["temporary_password"]
            assert len(temp_pw) >= 8
            assert temp_pw != TEST_USER_PASSWORD
            assert reset_data["username"] == TEST_USER_USERNAME

            # Temporary password must never be logged or stored in plain text.
            assert temp_pw not in caplog.text
            db_session.refresh(test_user)
            assert test_user.must_change_password is True
            assert test_user.token_version == old_tv + 1
            assert temp_pw not in test_user.password_hash

            # Employee's previous session is immediately invalidated.
            assert emp_session.get("/api/auth/me").status_code == 401
            assert emp_session.get("/api/dashboard/me").status_code == 401

            # Old password no longer works.
            assert emp_session.post(
                "/api/auth/login",
                json={"username": TEST_USER_USERNAME, "password": TEST_USER_PASSWORD},
            ).status_code == 401

            # Login with the temporary password succeeds with must_change_password=True.
            login_resp = emp_session.post(
                "/api/auth/login",
                json={"username": TEST_USER_USERNAME, "password": temp_pw},
            )
            assert login_resp.status_code == 200
            assert login_resp.json()["must_change_password"] is True

            # Capture token issued during temp-password login to verify it is revoked after change.
            temp_token_cookie = emp_session.cookies.get(ACCESS_TOKEN_COOKIE_NAME)

            # App endpoints are blocked until password is changed.
            for method, path in (
                ("GET", "/api/dashboard/me"),
                ("GET", "/api/projects"),
                ("GET", "/api/tasks"),
                ("GET", "/api/employees"),
            ):
                blocked = emp_session.request(method, path)
                assert blocked.status_code == 403, f"Expected 403 for {method} {path}"
                assert "change your password" in blocked.json()["detail"].lower()

            # /api/auth/me stays readable so the frontend can redirect to /change-password.
            me_resp = emp_session.get("/api/auth/me")
            assert me_resp.status_code == 200
            assert me_resp.json()["must_change_password"] is True

            # Changing the temporary password unlocks the app and clears must_change_password.
            changed = emp_session.post(
                "/api/auth/change-password",
                json={
                    "current_password": temp_pw,
                    "new_password": "FinalUserPassword123",
                    "confirm_password": "FinalUserPassword123",
                },
            )
            assert changed.status_code == 200
            assert changed.json()["must_change_password"] is False

            assert emp_session.get("/api/dashboard/me").status_code == 200
            assert emp_session.get("/api/projects").status_code == 200

            # Old temp-password session token is now invalid.
            with TestClient(app) as stale_client:
                stale_client.cookies.set(ACCESS_TOKEN_COOKIE_NAME, temp_token_cookie)
                assert stale_client.get("/api/auth/me").status_code == 401

            # Logout works while must_change_password is True as well.
            second_reset = admin_session.post(f"/api/employees/{test_user.id}/reset-password")
            assert second_reset.status_code == 200
            second_temp = second_reset.json()["temporary_password"]
            assert emp_session.get("/api/dashboard/me").status_code == 401
            assert emp_session.post(
                "/api/auth/login",
                json={"username": TEST_USER_USERNAME, "password": second_temp},
            ).status_code == 200
            assert emp_session.post("/api/auth/logout").status_code == 200
            assert emp_session.get("/api/auth/me").status_code == 401
    finally:
        app.dependency_overrides.clear()


def test_admin_with_must_change_password_is_blocked_from_admin_routes(
    db_session: Session,
    admin_user: Employee,
) -> None:
    admin_user.must_change_password = True
    db_session.commit()

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as c:
            resp = c.post(
                "/api/auth/login",
                json={"username": ADMIN_USER_USERNAME, "password": ADMIN_USER_PASSWORD},
            )
            assert resp.status_code == 200
            assert resp.json()["must_change_password"] is True

            assert c.get("/api/dashboard").status_code == 403
            assert c.get("/api/employees").status_code == 403
            assert c.get("/api/projects").status_code == 403
            assert c.post("/api/auth/logout").status_code == 200
    finally:
        app.dependency_overrides.clear()
