from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import hash_password
from app.main import app
from app.models import Company, Employee, Project, ProjectMember, Task, TaskPriority, TaskStatus

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPEG_BYTES = b"\xff\xd8\xff\xe0" + b"\x00" * 32
GIF_BYTES = b"GIF89a" + b"\x00" * 32
WEBP_BYTES = b"RIFF\x24\x00\x00\x00WEBP" + b"\x00" * 32
PDF_BYTES = b"%PDF-1.4\n%test\n"


def _login_client(db_session: Session, username: str, password: str) -> TestClient:
    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    resp = client.post("/api/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    return client


@pytest.fixture()
def temp_upload_dir(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    get_settings.cache_clear()
    try:
        yield tmp_path
    finally:
        get_settings.cache_clear()


def _seed_attachment_world(db_session: Session):
    comp_a = Company(name="Attach Alpha")
    comp_b = Company(name="Attach Beta")
    db_session.add_all([comp_a, comp_b])
    db_session.flush()

    admin_a = Employee(
        company_id=comp_a.id,
        name="Admin A",
        username="att_admin_a",
        email="att_admin_a@example.com",
        role="Admin",
        is_admin=True,
        password_hash=hash_password("PassAlpha123"),
    )
    member_a = Employee(
        company_id=comp_a.id,
        name="Member Alice",
        username="att_alice",
        email="att_alice@example.com",
        role="Developer",
        is_admin=False,
        password_hash=hash_password("PassAlpha123"),
    )
    non_member_a = Employee(
        company_id=comp_a.id,
        name="Outsider Bob",
        username="att_bob",
        email="att_bob@example.com",
        role="QA",
        is_admin=False,
        password_hash=hash_password("PassAlpha123"),
    )
    other_member_a = Employee(
        company_id=comp_a.id,
        name="Member Dave",
        username="att_dave",
        email="att_dave@example.com",
        role="DevOps",
        is_admin=False,
        password_hash=hash_password("PassAlpha123"),
    )
    admin_b = Employee(
        company_id=comp_b.id,
        name="Admin B",
        username="att_admin_b",
        email="att_admin_b@example.com",
        role="Admin",
        is_admin=True,
        password_hash=hash_password("PassBeta123"),
    )
    proj_a = Project(company_id=comp_a.id, name="Alpha Files", description="A")
    proj_b = Project(company_id=comp_b.id, name="Beta Files", description="B")
    db_session.add_all([admin_a, member_a, non_member_a, other_member_a, admin_b, proj_a, proj_b])
    db_session.commit()
    return comp_a, comp_b, admin_a, member_a, non_member_a, other_member_a, admin_b, proj_a, proj_b


def test_project_members_management_and_auto_add_on_assign(db_session: Session) -> None:
    _ca, _cb, _admin_a, alice, bob, _dave, _admin_b, proj_a, proj_b = _seed_attachment_world(db_session)
    admin_client = _login_client(db_session, "att_admin_a", "PassAlpha123")
    alice_client = _login_client(db_session, "att_alice", "PassAlpha123")
    try:
        # Assigning a task to Alice auto-adds her as a project member.
        task_resp = admin_client.post(
            "/api/tasks",
            json={"project_id": proj_a.id, "assigned_to": alice.id, "title": "First task"},
        )
        assert task_resp.status_code == 201
        members = admin_client.get(f"/api/projects/{proj_a.id}/members").json()
        assert [m["employee_id"] for m in members] == [alice.id]

        # Employee cannot manage members (403).
        assert alice_client.post(
            f"/api/projects/{proj_a.id}/members",
            json={"employee_id": bob.id},
        ).status_code == 403
        assert alice_client.delete(
            f"/api/projects/{proj_a.id}/members/{alice.id}"
        ).status_code == 403

        # Admin adds Bob; duplicate returns 409; Company B project returns 404.
        assert admin_client.post(
            f"/api/projects/{proj_a.id}/members",
            json={"employee_id": bob.id},
        ).status_code == 201
        assert admin_client.post(
            f"/api/projects/{proj_a.id}/members",
            json={"employee_id": bob.id},
        ).status_code == 409
        assert admin_client.post(
            f"/api/projects/{proj_b.id}/members",
            json={"employee_id": bob.id},
        ).status_code == 404

        # Reassigning existing task to Bob keeps Bob; removing Bob works.
        assert admin_client.delete(f"/api/projects/{proj_a.id}/members/{bob.id}").status_code == 204
        assert admin_client.patch(
            f"/api/tasks/{task_resp.json()['id']}",
            json={"assigned_to": bob.id},
        ).status_code == 200
        rows = db_session.scalars(
            select(ProjectMember).where(ProjectMember.project_id == proj_a.id)
        ).all()
        assert {r.employee_id for r in rows} == {alice.id, bob.id}
    finally:
        admin_client.close()
        alice_client.close()
        app.dependency_overrides.clear()


def test_attachment_magic_bytes_size_limit_and_types(
    db_session: Session,
    temp_upload_dir: Path,
) -> None:
    _ca, _cb, _admin_a, alice, _bob, _dave, _admin_b, proj_a, _proj_b = _seed_attachment_world(db_session)
    admin_client = _login_client(db_session, "att_admin_a", "PassAlpha123")
    try:
        # Allowed real formats: PNG, JPEG, GIF, WEBP, PDF.
        for filename, content, expected_type in (
            ("shot.png", PNG_BYTES, "image/png"),
            ("photo.jpg", JPEG_BYTES, "image/jpeg"),
            ("anim.gif", GIF_BYTES, "image/gif"),
            ("pic.webp", WEBP_BYTES, "image/webp"),
            ("doc.pdf", PDF_BYTES, "application/pdf"),
        ):
            resp = admin_client.post(
                f"/api/projects/{proj_a.id}/attachments",
                files={"file": (filename, content, "application/octet-stream")},
            )
            assert resp.status_code == 201, f"Failed for {filename}: {resp.text}"
            assert resp.json()["content_type"] == expected_type
            assert resp.json()["size_bytes"] == len(content)

        # Fake extension / spoofed MIME type rejected by magic bytes (422).
        fake = admin_client.post(
            f"/api/projects/{proj_a.id}/attachments",
            files={"file": ("evil.png", b"#!/bin/sh\necho hi\n", "image/png")},
        )
        assert fake.status_code == 422

        # Empty file rejected (422).
        empty = admin_client.post(
            f"/api/projects/{proj_a.id}/attachments",
            files={"file": ("empty.pdf", b"", "application/pdf")},
        )
        assert empty.status_code == 422

        # File > 10 MB rejected with 413.
        too_big = PNG_BYTES + b"\x00" * (10 * 1024 * 1024)
        big_resp = admin_client.post(
            f"/api/projects/{proj_a.id}/attachments",
            files={"file": ("huge.png", too_big, "image/png")},
        )
        assert big_resp.status_code == 413

        # Files are stored under random keys inside upload_dir (not original filename).
        stored_names = {p.name for p in temp_upload_dir.iterdir()}
        assert len(stored_names) == 5
        assert "shot.png" not in stored_names
    finally:
        admin_client.close()
        app.dependency_overrides.clear()


def test_attachment_permissions_isolation_archive_and_delete(
    db_session: Session,
    temp_upload_dir: Path,
) -> None:
    _ca, _cb, _admin_a, alice, bob, dave, _admin_b, proj_a, _proj_b = _seed_attachment_world(db_session)
    db_session.add_all(
        [
            ProjectMember(project_id=proj_a.id, employee_id=alice.id),
            ProjectMember(project_id=proj_a.id, employee_id=dave.id),
        ]
    )
    task = Task(
        project_id=proj_a.id,
        assigned_to=alice.id,
        title="Task file",
        description="",
        status=TaskStatus.TODO,
        priority=TaskPriority.MEDIUM,
        position=0,
    )
    db_session.add(task)
    db_session.commit()

    admin_a_client = _login_client(db_session, "att_admin_a", "PassAlpha123")
    alice_client = _login_client(db_session, "att_alice", "PassAlpha123")
    bob_client = _login_client(db_session, "att_bob", "PassAlpha123")
    dave_client = _login_client(db_session, "att_dave", "PassAlpha123")
    admin_b_client = _login_client(db_session, "att_admin_b", "PassBeta123")
    try:
        # Non-member employee (Bob) cannot upload -> 403.
        assert bob_client.post(
            f"/api/projects/{proj_a.id}/attachments",
            files={"file": ("bob.png", PNG_BYTES, "image/png")},
        ).status_code == 403

        # Member Alice uploads a task-linked image.
        up = alice_client.post(
            f"/api/projects/{proj_a.id}/attachments",
            data={"task_id": str(task.id)},
            files={"file": ("alice.png", PNG_BYTES, "image/png")},
        )
        assert up.status_code == 201
        att_id = up.json()["id"]
        assert up.json()["task_id"] == task.id
        assert up.json()["uploader_name"] == alice.name

        # Download checks permissions on every request.
        assert alice_client.get(f"/api/attachments/{att_id}/download").status_code == 200
        dl_inline = alice_client.get(f"/api/attachments/{att_id}/download?inline=true")
        assert dl_inline.status_code == 200
        assert dl_inline.headers.get("x-content-type-options") == "nosniff"
        assert "inline" in dl_inline.headers.get("content-disposition", "")
        assert dave_client.get(f"/api/attachments/{att_id}/download").status_code == 200
        assert admin_a_client.get(f"/api/attachments/{att_id}/download").status_code == 200
        assert bob_client.get(f"/api/attachments/{att_id}/download").status_code == 403
        assert admin_b_client.get(f"/api/attachments/{att_id}/download").status_code == 404

        # Other member (Dave) cannot delete Alice's file -> 403; Company B admin -> 404.
        assert dave_client.delete(f"/api/attachments/{att_id}").status_code == 403
        assert admin_b_client.delete(f"/api/attachments/{att_id}").status_code == 404

        # Archive project -> upload, member edits, and delete return 409; download still works for member.
        assert admin_a_client.post(f"/api/projects/{proj_a.id}/archive").status_code == 200
        assert alice_client.post(
            f"/api/projects/{proj_a.id}/attachments",
            files={"file": ("blocked.png", PNG_BYTES, "image/png")},
        ).status_code == 409
        assert alice_client.delete(f"/api/attachments/{att_id}").status_code == 409
        assert admin_a_client.post(
            f"/api/projects/{proj_a.id}/members",
            json={"employee_id": bob.id},
        ).status_code == 409
        assert alice_client.get(f"/api/attachments/{att_id}/download").status_code == 200

        # Restore -> uploader can delete, file removed from disk.
        assert admin_a_client.post(f"/api/projects/{proj_a.id}/restore").status_code == 200
        assert alice_client.delete(f"/api/attachments/{att_id}").status_code == 204
        assert list(temp_upload_dir.iterdir()) == []
    finally:
        admin_a_client.close()
        alice_client.close()
        bob_client.close()
        dave_client.close()
        admin_b_client.close()
        app.dependency_overrides.clear()
