from fastapi.testclient import TestClient

from app.models.employee import Employee


def test_list_employees_contains_logged_in_user(
    auth_client: TestClient,
    test_user: Employee,
) -> None:
    response = auth_client.get("/api/employees")
    assert response.status_code == 200
    items = response.json()
    assert len(items) == 1
    assert items[0]["username"] == test_user.username
    assert "password_hash" not in items[0]


def test_create_list_and_get_employee(auth_client: TestClient) -> None:
    create_response = auth_client.post(
        "/api/employees",
        json={
            "name": "  Kiran Patel  ",
            "username": "  Kiran.P  ",
            "email": "  Kiran.Patel@Example.com  ",
            "role": "  QA Engineer  ",
            "password": "StrongPassword123",
        },
    )
    assert create_response.status_code == 201
    created = create_response.json()
    assert created["name"] == "Kiran Patel"
    assert created["username"] == "kiran.p"
    assert created["email"] == "kiran.patel@example.com"
    assert created["role"] == "QA Engineer"
    assert "password" not in created
    assert "password_hash" not in created
    assert "created_at" in created

    list_response = auth_client.get("/api/employees")
    assert list_response.status_code == 200
    assert len(list_response.json()) == 2

    get_response = auth_client.get(f"/api/employees/{created['id']}")
    assert get_response.status_code == 200
    assert get_response.json()["email"] == "kiran.patel@example.com"


def test_get_employee_not_found(auth_client: TestClient) -> None:
    response = auth_client.get("/api/employees/9999")
    assert response.status_code == 404
    assert response.json() == {"detail": "Employee with id 9999 not found."}


def test_create_employee_duplicate_email_or_username_conflict(auth_client: TestClient) -> None:
    first = auth_client.post(
        "/api/employees",
        json={
            "name": "Ananya Rao",
            "username": "ananya",
            "email": "ananya@example.com",
            "role": "Developer",
            "password": "Password123",
        },
    )
    assert first.status_code == 201

    dup_email = auth_client.post(
        "/api/employees",
        json={
            "name": "Ananya Second",
            "username": "ananya2",
            "email": "ANANYA@example.com",
            "role": "Lead",
            "password": "Password123",
        },
    )
    assert dup_email.status_code == 409
    assert dup_email.json() == {"detail": "An employee with this email already exists."}

    dup_username = auth_client.post(
        "/api/employees",
        json={
            "name": "Other User",
            "username": "ANANYA",
            "email": "other@example.com",
            "role": "Lead",
            "password": "Password123",
        },
    )
    assert dup_username.status_code == 409
    assert dup_username.json() == {"detail": "An employee with this username already exists."}


def test_create_employee_validation_errors(auth_client: TestClient) -> None:
    blank_name = auth_client.post(
        "/api/employees",
        json={
            "name": "   ",
            "username": "valid1",
            "email": "valid1@example.com",
            "role": "Dev",
            "password": "Password123",
        },
    )
    assert blank_name.status_code == 422

    blank_role = auth_client.post(
        "/api/employees",
        json={
            "name": "Valid",
            "username": "valid2",
            "email": "valid2@example.com",
            "role": "   ",
            "password": "Password123",
        },
    )
    assert blank_role.status_code == 422

    invalid_email = auth_client.post(
        "/api/employees",
        json={
            "name": "Valid",
            "username": "valid3",
            "email": "not-an-email",
            "role": "Dev",
            "password": "Password123",
        },
    )
    assert invalid_email.status_code == 422

    short_password = auth_client.post(
        "/api/employees",
        json={
            "name": "Valid",
            "username": "valid4",
            "email": "valid4@example.com",
            "role": "Dev",
            "password": "short",
        },
    )
    assert short_password.status_code == 422

    spaced_username = auth_client.post(
        "/api/employees",
        json={
            "name": "Valid",
            "username": "bad user",
            "email": "valid5@example.com",
            "role": "Dev",
            "password": "Password123",
        },
    )
    assert spaced_username.status_code == 422
