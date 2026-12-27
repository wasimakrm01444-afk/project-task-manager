from fastapi.testclient import TestClient


def test_list_employees_empty(client: TestClient) -> None:
    response = client.get("/api/employees")
    assert response.status_code == 200
    assert response.json() == []


def test_create_list_and_get_employee(client: TestClient) -> None:
    create_response = client.post(
        "/api/employees",
        json={
            "name": "  Kiran Patel  ",
            "email": "  Kiran.Patel@Example.com  ",
            "role": "  QA Engineer  ",
        },
    )
    assert create_response.status_code == 201
    created = create_response.json()
    assert created["id"] == 1
    assert created["name"] == "Kiran Patel"
    assert created["email"] == "kiran.patel@example.com"
    assert created["role"] == "QA Engineer"
    assert "created_at" in created

    list_response = client.get("/api/employees")
    assert list_response.status_code == 200
    assert len(list_response.json()) == 1

    get_response = client.get(f"/api/employees/{created['id']}")
    assert get_response.status_code == 200
    assert get_response.json()["email"] == "kiran.patel@example.com"


def test_get_employee_not_found(client: TestClient) -> None:
    response = client.get("/api/employees/9999")
    assert response.status_code == 404
    assert response.json() == {"detail": "Employee with id 9999 not found."}


def test_create_employee_duplicate_email_conflict(client: TestClient) -> None:
    payload = {
        "name": "Ananya Rao",
        "email": "ananya@example.com",
        "role": "Developer",
    }
    first = client.post("/api/employees", json=payload)
    assert first.status_code == 201

    duplicate = client.post(
        "/api/employees",
        json={
            "name": "Ananya Second",
            "email": "ANANYA@example.com",
            "role": "Lead",
        },
    )
    assert duplicate.status_code == 409
    assert duplicate.json() == {"detail": "An employee with this email already exists."}


def test_create_employee_validation_errors(client: TestClient) -> None:
    blank_name = client.post(
        "/api/employees",
        json={"name": "   ", "email": "valid@example.com", "role": "Dev"},
    )
    assert blank_name.status_code == 422

    blank_role = client.post(
        "/api/employees",
        json={"name": "Valid", "email": "valid@example.com", "role": "   "},
    )
    assert blank_role.status_code == 422

    invalid_email = client.post(
        "/api/employees",
        json={"name": "Valid", "email": "not-an-email", "role": "Dev"},
    )
    assert invalid_email.status_code == 422
