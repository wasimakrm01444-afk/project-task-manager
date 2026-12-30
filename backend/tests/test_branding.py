from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import hash_password
from app.main import app
from app.models import Company, Employee

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPEG_BYTES = b"\xff\xd8\xff\xe0" + b"\x00" * 32
WEBP_BYTES = b"RIFF\x24\x00\x00\x00WEBP" + b"\x00" * 32
GIF_BYTES = b"GIF89a" + b"\x00" * 32
PDF_BYTES = b"%PDF-1.4\n%test\n"


@pytest.fixture()
def temp_logo_dir(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    get_settings.cache_clear()
    try:
        yield tmp_path
    finally:
        get_settings.cache_clear()


def _seed_branding_world(db_session: Session):
    comp_a = Company(name="Brand Alpha")
    comp_b = Company(name="Brand Beta")
    db_session.add_all([comp_a, comp_b])
    db_session.flush()

    admin_a = Employee(
        company_id=comp_a.id,
        name="Admin A",
        username="br_admin_a",
        email="br_admin_a@example.com",
        role="Admin",
        is_admin=True,
        is_super_admin=False,
        password_hash=hash_password("PassAlpha123"),
    )
    emp_a = Employee(
        company_id=comp_a.id,
        name="Alice A",
        username="br_alice",
        email="br_alice@example.com",
        role="Developer",
        is_admin=False,
        is_super_admin=False,
        password_hash=hash_password("PassAlpha123"),
    )
    admin_b = Employee(
        company_id=comp_b.id,
        name="Admin B",
        username="br_admin_b",
        email="br_admin_b@example.com",
        role="Admin",
        is_admin=True,
        is_super_admin=False,
        password_hash=hash_password("PassBeta123"),
    )
    db_session.add_all([admin_a, emp_a, admin_b])
    db_session.commit()
    return comp_a, comp_b, admin_a, emp_a, admin_b


def test_branding_color_logo_validation_permissions_and_isolation(
    db_session: Session,
    admin_user: Employee,
    temp_logo_dir: Path,
) -> None:
    comp_a, comp_b, _admin_a, _emp_a, _admin_b = _seed_branding_world(db_session)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with (
            TestClient(app) as admin_a_c,
            TestClient(app) as emp_a_c,
            TestClient(app) as super_c,
        ):
            assert admin_a_c.post("/api/auth/login", json={"username": "br_admin_a", "password": "PassAlpha123"}).status_code == 200
            assert emp_a_c.post("/api/auth/login", json={"username": "br_alice", "password": "PassAlpha123"}).status_code == 200
            assert super_c.post("/api/auth/login", json={"username": admin_user.username, "password": "AdminTestPassword123"}).status_code == 200

            # Employee gets 403 on branding/logo changes.
            assert emp_a_c.patch(f"/api/companies/{comp_a.id}/branding", json={"brand_color": "#0055aa"}).status_code == 403
            assert emp_a_c.post(
                f"/api/companies/{comp_a.id}/logo",
                files={"file": ("logo.png", PNG_BYTES, "image/png")},
            ).status_code == 403

            # Company Admin A updates own color, rejected on invalid hex and on Company B (404).
            ok = admin_a_c.patch(f"/api/companies/{comp_a.id}/branding", json={"brand_color": " #1D4ED8 "})
            assert ok.status_code == 200
            assert ok.json()["brand_color"] == "#1d4ed8"
            assert admin_a_c.patch(f"/api/companies/{comp_a.id}/branding", json={"brand_color": "blue"}).status_code == 422
            assert admin_a_c.patch(f"/api/companies/{comp_a.id}/branding", json={"brand_color": "#12345"}).status_code == 422
            assert admin_a_c.patch(f"/api/companies/{comp_b.id}/branding", json={"brand_color": "#111111"}).status_code == 404

            # Logo magic bytes: PNG, JPEG, WEBP pass; GIF, PDF, fake fail (422); >2 MB fails (413).
            for filename, content, mime in (
                ("a.png", PNG_BYTES, "image/png"),
                ("a.jpg", JPEG_BYTES, "image/jpeg"),
                ("a.webp", WEBP_BYTES, "image/webp"),
            ):
                up = admin_a_c.post(
                    f"/api/companies/{comp_a.id}/logo",
                    files={"file": (filename, content, "application/octet-stream")},
                )
                assert up.status_code == 200
                assert up.json()["has_logo"] is True
                dl = emp_a_c.get(f"/api/companies/{comp_a.id}/logo")
                assert dl.status_code == 200
                assert dl.headers["content-type"] == mime

            for bad_name, bad_bytes in (
                ("a.gif", GIF_BYTES),
                ("a.pdf", PDF_BYTES),
                ("fake.png", b"not an image"),
                ("empty.png", b""),
            ):
                assert admin_a_c.post(
                    f"/api/companies/{comp_a.id}/logo",
                    files={"file": (bad_name, bad_bytes, "image/png")},
                ).status_code == 422

            oversized = PNG_BYTES + b"\x00" * (2 * 1024 * 1024)
            assert admin_a_c.post(
                f"/api/companies/{comp_a.id}/logo",
                files={"file": ("big.png", oversized, "image/png")},
            ).status_code == 413

            # Super Admin updates Company B branding & logo; Company A cannot fetch Company B logo (404).
            assert super_c.patch(f"/api/companies/{comp_b.id}/branding", json={"brand_color": "#16a34a"}).status_code == 200
            assert super_c.post(
                f"/api/companies/{comp_b.id}/logo",
                files={"file": ("b.png", PNG_BYTES, "image/png")},
            ).status_code == 200
            assert admin_a_c.get(f"/api/companies/{comp_b.id}/logo").status_code == 404
            assert admin_a_c.delete(f"/api/companies/{comp_b.id}/logo").status_code == 404

            # /api/auth/me exposes company branding for sidebar.
            me_a = emp_a_c.get("/api/auth/me").json()
            assert me_a["company_brand_color"] == "#1d4ed8"
            assert me_a["company_has_logo"] is True

            # Reset color & remove logo.
            assert admin_a_c.patch(f"/api/companies/{comp_a.id}/branding", json={"brand_color": None}).status_code == 200
            assert admin_a_c.delete(f"/api/companies/{comp_a.id}/logo").status_code == 204
            assert admin_a_c.get(f"/api/companies/{comp_a.id}/logo").status_code == 404
            # Only Company B logo remains in temp_logo_dir.
            assert len(list(temp_logo_dir.iterdir())) == 1
    finally:
        app.dependency_overrides.clear()
