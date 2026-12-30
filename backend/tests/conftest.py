import os
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import hash_password
from app.main import app
from app.models.company import Company
from app.models.employee import Employee
from app.repositories.company_repository import DEFAULT_COMPANY_NAME

TEST_USER_USERNAME = "tester"
TEST_USER_PASSWORD = "TestPassword123"
ADMIN_USER_USERNAME = "admin_test"
ADMIN_USER_PASSWORD = "AdminTestPassword123"


def _build_test_database_url() -> tuple[str, str, str]:
    """Build an isolated test database URL and guarantee it is not the main DB."""
    main_url = make_url(get_settings().get_database_url())
    main_db_name = main_url.database or ""

    override_url = os.getenv("TEST_DATABASE_URL")
    if override_url:
        test_url = make_url(override_url)
    else:
        test_url = main_url.set(database=f"{main_db_name}_test")

    test_db_name = test_url.database or ""
    if not test_db_name.endswith("_test"):
        raise RuntimeError(
            f"Safety check failed: test database '{test_db_name}' must end with '_test'."
        )
    if test_db_name == main_db_name:
        raise RuntimeError(
            "Safety check failed: tests cannot run against the main database."
        )

    admin_url = test_url.set(database="postgres")
    return (
        test_url.render_as_string(hide_password=False),
        admin_url.render_as_string(hide_password=False),
        test_db_name,
    )


def _ensure_test_database_exists(admin_url: str, test_db_name: str) -> None:
    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    try:
        with admin_engine.connect() as conn:
            exists = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :db_name"),
                {"db_name": test_db_name},
            ).scalar()
            if not exists:
                conn.execute(text(f'CREATE DATABASE "{test_db_name}"'))
    finally:
        admin_engine.dispose()


@pytest.fixture(scope="session")
def test_engine():
    settings = get_settings()
    if not settings.secret_key.strip():
        os.environ["SECRET_KEY"] = "pytest-only-test-secret-key-not-for-production"
        get_settings.cache_clear()
    if len(get_settings().demo_user_password) < 8:
        os.environ["DEMO_USER_PASSWORD"] = "pytest-only-demo-pass"
        get_settings.cache_clear()
    if len(get_settings().admin_password) < 8:
        os.environ["ADMIN_PASSWORD"] = "pytest-only-admin-pass"
        get_settings.cache_clear()

    test_url, admin_url, test_db_name = _build_test_database_url()
    _ensure_test_database_exists(admin_url, test_db_name)

    alembic_ini = Path(__file__).resolve().parent.parent / "alembic.ini"
    alembic_cfg = Config(str(alembic_ini))
    alembic_cfg.attributes["database_url"] = test_url
    command.upgrade(alembic_cfg, "head")

    engine = create_engine(test_url, pool_pre_ping=True)
    yield engine
    engine.dispose()


@pytest.fixture()
def db_session(test_engine) -> Generator[Session, None, None]:
    with test_engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE TABLE issue_activities, issue_comments, issues, attachments, "
                "project_members, notifications, task_activities, tasks, projects, "
                "employees, companies RESTART IDENTITY CASCADE"
            )
        )

    TestingSessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """Unauthenticated test client (no login cookie)."""
    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture()
def default_company(db_session: Session) -> Company:
    company = Company(name=DEFAULT_COMPANY_NAME)
    db_session.add(company)
    db_session.commit()
    db_session.refresh(company)
    return company


@pytest.fixture()
def test_user(db_session: Session, default_company: Company) -> Employee:
    """Regular non-admin employee in Default Company."""
    user = Employee(
        company_id=default_company.id,
        name="Test User",
        username=TEST_USER_USERNAME,
        email="tester@example.com",
        role="Tester",
        is_admin=False,
        is_super_admin=False,
        password_hash=hash_password(TEST_USER_PASSWORD),
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture()
def admin_user(db_session: Session, default_company: Company) -> Employee:
    """Super Admin account in Default Company (excluded from assignee lists, dashboard, progress)."""
    admin = Employee(
        company_id=default_company.id,
        name="Test Admin",
        username=ADMIN_USER_USERNAME,
        email="admin_test@example.com",
        role="Super Administrator",
        is_admin=True,
        is_super_admin=True,
        password_hash=hash_password(ADMIN_USER_PASSWORD),
    )
    db_session.add(admin)
    db_session.commit()
    db_session.refresh(admin)
    return admin


@pytest.fixture()
def auth_client(
    client: TestClient,
    admin_user: Employee,
) -> Generator[TestClient, None, None]:
    """Authenticated admin test client carrying a real HttpOnly JWT cookie."""
    resp = client.post(
        "/api/auth/login",
        json={"username": ADMIN_USER_USERNAME, "password": ADMIN_USER_PASSWORD},
    )
    assert resp.status_code == 200
    yield client


@pytest.fixture()
def employee_client(
    db_session: Session,
    test_user: Employee,
) -> Generator[TestClient, None, None]:
    """Separate authenticated non-admin employee test client."""
    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as emp_client:
            resp = emp_client.post(
                "/api/auth/login",
                json={"username": TEST_USER_USERNAME, "password": TEST_USER_PASSWORD},
            )
            assert resp.status_code == 200
            yield emp_client
    finally:
        app.dependency_overrides.clear()
