from fastapi.testclient import TestClient


def test_list_projects_empty(auth_client: TestClient) -> None:
    response = auth_client.get("/api/projects")
    assert response.status_code == 200
    assert response.json() == []


def test_create_list_get_update_and_delete_project(auth_client: TestClient) -> None:
    create_response = auth_client.post(
        "/api/projects",
        json={
            "name": "  Mobile App  ",
            "description": "  Build the Android and iOS tracker.  ",
        },
    )
    assert create_response.status_code == 201
    created = create_response.json()
    project_id = created["id"]
    assert created["name"] == "Mobile App"
    assert created["description"] == "Build the Android and iOS tracker."

    list_response = auth_client.get("/api/projects")
    assert list_response.status_code == 200
    assert len(list_response.json()) == 1

    get_response = auth_client.get(f"/api/projects/{project_id}")
    assert get_response.status_code == 200
    assert get_response.json()["name"] == "Mobile App"

    update_response = auth_client.patch(
        f"/api/projects/{project_id}",
        json={"name": "  Mobile App v2  "},
    )
    assert update_response.status_code == 200
    updated = update_response.json()
    assert updated["name"] == "Mobile App v2"
    assert updated["description"] == "Build the Android and iOS tracker."

    delete_response = auth_client.delete(f"/api/projects/{project_id}")
    assert delete_response.status_code == 204

    after_delete = auth_client.get(f"/api/projects/{project_id}")
    assert after_delete.status_code == 404


def test_project_not_found_errors(auth_client: TestClient) -> None:
    get_resp = auth_client.get("/api/projects/9999")
    assert get_resp.status_code == 404
    assert get_resp.json() == {"detail": "Project with id 9999 not found."}

    patch_resp = auth_client.patch("/api/projects/9999", json={"name": "New Name"})
    assert patch_resp.status_code == 404

    delete_resp = auth_client.delete("/api/projects/9999")
    assert delete_resp.status_code == 404


def test_project_validation_errors(auth_client: TestClient) -> None:
    blank_create = auth_client.post(
        "/api/projects",
        json={"name": "   ", "description": "Valid description"},
    )
    assert blank_create.status_code == 422

    blank_desc = auth_client.post(
        "/api/projects",
        json={"name": "Valid name", "description": ""},
    )
    assert blank_desc.status_code == 422

    created = auth_client.post(
        "/api/projects",
        json={"name": "Keep Me", "description": "Original description"},
    )
    project_id = created.json()["id"]

    blank_update = auth_client.patch(
        f"/api/projects/{project_id}",
        json={"name": "   "},
    )
    assert blank_update.status_code == 422

    null_update = auth_client.patch(
        f"/api/projects/{project_id}",
        json={"description": None},
    )
    assert null_update.status_code == 422
