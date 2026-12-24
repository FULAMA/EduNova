"""Real PostgreSQL admissions workflows; requires an explicitly disposable B+ database."""

import base64
from datetime import datetime, timedelta, timezone
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from urllib.parse import unquote, urlsplit
from uuid import UUID, uuid4

import pytest
import jwt
from fastapi.testclient import TestClient

from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import seed_membership


_POSTGRES_URL_ENV = "EDUNOVA_TEST_POSTGRES_URL"
_PASSWORD = "Bplus-Disposable-Postgres-Password-2026!"
_DOCUMENT_KEY = base64.urlsafe_b64encode(bytes(range(32))).decode("ascii")


def _postgres_url(monkeypatch) -> str:
    database_url = os.getenv(_POSTGRES_URL_ENV)
    if not database_url:
        pytest.skip(f"Set {_POSTGRES_URL_ENV} to an isolated disposable PostgreSQL database.")
    parsed = urlsplit(database_url)
    database_name = unquote(parsed.path.lstrip("/"))
    if parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
        pytest.fail("Disposable PostgreSQL tests are restricted to loopback.")
    if parsed.port in {5432, 5433}:
        pytest.fail("Refusing to run disposable PostgreSQL tests on an existing standard port.")
    if not database_name.startswith("edunova_bplus"):
        pytest.fail("Disposable database name must start with edunova_bplus.")

    monkeypatch.setenv("EDUNOVA_DATABASE_URL", database_url)
    monkeypatch.setenv("EDUNOVA_ENVIRONMENT", "test")
    monkeypatch.setenv("EDUNOVA_JWT_SECRET", TEST_JWT_SECRET)
    monkeypatch.setenv("EDUNOVA_DEV_SEED", "false")
    monkeypatch.setenv("EDUNOVA_DOCUMENT_ENCRYPTION_KEY", _DOCUMENT_KEY)
    return database_url


def _container(monkeypatch) -> ApplicationContainer:
    _postgres_url(monkeypatch)
    container = ApplicationContainer()
    with container._database.connect() as connection:
        version = connection.execute(
            "SELECT MAX(version) AS version FROM schema_migrations",
        ).fetchone()["version"]
    if version != "092":
        container._database.close()
        pytest.fail(f"Expected disposable PostgreSQL schema 092, found {version!r}.")
    return container


def _client(container: ApplicationContainer, role: str, tenant_id: UUID) -> TestClient:
    user = User(
        uuid4(), f"{role.lower()}-{uuid4().hex[:12]}@example.test", "not-used", role,
    )
    container._user_repository().save(user)
    seed_membership(container, user.id, tenant_id=tenant_id, role=role)
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id, role=role, tenant_id=tenant_id,
    )
    client = TestClient(create_app(container))
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client


def _school(admin: TestClient) -> tuple[str, str]:
    suffix = uuid4().hex[:8]
    year = admin.post("/academic-years", json={
        "label": "2026-2027",
        "start_date": "2026-09-01", "end_date": "2027-06-30",
    })
    assert year.status_code == 201, year.text
    year_id = year.json()["id"]
    activated = admin.post(f"/academic-years/{year_id}/activate")
    assert activated.status_code == 200, activated.text
    academic_class = admin.post(
        "/classes", json={"name": f"Classe PostgreSQL {suffix}"},
    )
    assert academic_class.status_code == 201, academic_class.text
    return year_id, academic_class.json()["id"]


def _policy(admin: TestClient, year_id: str, class_id: str, *, documents=False):
    response = admin.put("/admissions/policy", json={
        "required_fields": ["guardian_name"],
        "document_rules": ([{
            "category": "Acte de naissance", "required": True,
            "mime_types": ["application/pdf"], "max_bytes": 1_048_576,
        }] if documents else []),
        "allowed_year_ids": [year_id], "allowed_class_ids": [class_id],
        "review_days": 14, "complement_days": 7, "expiration_days": 30,
    })
    assert response.status_code == 200, response.text


def _application(client: TestClient, year_id: str, class_id: str, first_name: str):
    response = client.post("/admissions/applications", json={
        "first_name": first_name, "last_name": "Kanku",
        "candidate_data": {"guardian_name": "Parent PostgreSQL"},
        "target_year_id": year_id, "target_class_id": class_id,
    })
    assert response.status_code == 201, response.text
    return response.json()


def test_postgresql_admission_document_conversion_and_restart(monkeypatch):
    containers: list[ApplicationContainer] = []
    container = _container(monkeypatch)
    containers.append(container)
    try:
        tenant_id = uuid4()
        admin = _client(container, "ADMIN", tenant_id)
        direction = _client(container, "DIRECTION", tenant_id)
        secretary = _client(container, "SECRETARIAT", tenant_id)
        year_id, class_id = _school(admin)
        _policy(admin, year_id, class_id, documents=True)

        application = _application(secretary, year_id, class_id, "PostgreSQLNominal")
        app_id = application["id"]
        submitted = secretary.post(
            f"/admissions/applications/{app_id}/submit", json={"version": 1},
        )
        assert submitted.status_code == 200, submitted.text
        reviewed = secretary.post(
            f"/admissions/applications/{app_id}/review",
            json={"version": submitted.json()["version"]},
        )
        assert reviewed.status_code == 200, reviewed.text

        content = b"%PDF-1.4\nPostgreSQL disposable admission document"
        uploaded = secretary.post(
            f"/admissions/applications/{app_id}/documents", json={
                "category": "Acte de naissance", "title": "Acte de naissance",
                "filename": "acte.pdf", "mime_type": "application/pdf",
                "content_base64": base64.b64encode(content).decode("ascii"),
            },
        )
        assert uploaded.status_code == 201, uploaded.text
        document_id = uploaded.json()["id"]
        verified = secretary.post(
            f"/admissions/applications/{app_id}/documents/{document_id}/status",
            json={"status": "VERIFIED"},
        )
        assert verified.status_code == 200, verified.text
        download = secretary.get(
            f"/admissions/applications/{app_id}/documents/{document_id}/download",
        )
        assert download.status_code == 200
        assert download.content == content
        assert "E:\\" not in download.headers.get("content-disposition", "")

        current = secretary.get(f"/admissions/applications/{app_id}").json()
        ready = secretary.post(
            f"/admissions/applications/{app_id}/prepare-decision",
            json={"version": current["version"]},
        )
        assert ready.status_code == 200, ready.text
        accepted = direction.post(
            f"/admissions/applications/{app_id}/accept", json={
                "version": ready.json()["version"], "reason": "Dossier vérifié.",
            },
        )
        assert accepted.status_code == 200, accepted.text
        resolved = direction.post(
            f"/admissions/applications/{app_id}/resolve-identity", json={
                "version": accepted.json()["version"],
                "confirm_new_student": True,
                "reason": "Aucun homonyme actif n’a été trouvé.",
            },
        )
        assert resolved.status_code == 200, resolved.text
        converted = direction.post(
            f"/admissions/applications/{app_id}/convert", json={
                "version": resolved.json()["version"],
            },
        )
        assert converted.status_code == 200, converted.text
        result = converted.json()

        with container._database.connect() as connection:
            assert connection.execute(
                "SELECT COUNT(*) FROM students WHERE tenant_id=? AND id=?",
                (str(tenant_id), result["student_id"]),
            ).fetchone()[0] == 1
            assert connection.execute(
                "SELECT COUNT(*) FROM enrollments WHERE tenant_id=? AND id=?",
                (str(tenant_id), result["enrollment_id"]),
            ).fetchone()[0] == 1
            assert connection.execute(
                "SELECT COUNT(*) FROM student_assignments WHERE tenant_id=? AND id=?",
                (str(tenant_id), result["assignment_id"]),
            ).fetchone()[0] == 1
            actions = connection.execute(
                "SELECT action FROM admission_application_audit "
                "WHERE tenant_id=? AND application_id=? ORDER BY occurred_at,id",
                (str(tenant_id), app_id),
            ).fetchall()
        assert "CONVERTED" in [row["action"] for row in actions]

        auth = direction.headers["Authorization"]
        container._database.close()
        containers.remove(container)
        restarted = _container(monkeypatch)
        containers.append(restarted)
        after_restart = TestClient(create_app(restarted))
        after_restart.headers.update({"Authorization": auth})
        persisted = after_restart.get(f"/admissions/applications/{app_id}")
        assert persisted.status_code == 200, persisted.text
        assert persisted.json()["converted_at"] is not None
        assert after_restart.get(f"/admissions/applications/{app_id}/history").status_code == 200
    finally:
        for item in containers:
            item._database.close()


def test_postgresql_refusal_cancel_tenant_isolation_and_eight_roles(monkeypatch):
    container = _container(monkeypatch)
    try:
        tenant_id = uuid4()
        admin = _client(container, "ADMIN", tenant_id)
        direction = _client(container, "DIRECTION", tenant_id)
        secretary = _client(container, "SECRETARIAT", tenant_id)
        year_id, class_id = _school(admin)
        _policy(admin, year_id, class_id, documents=True)

        incomplete = secretary.post("/admissions/applications", json={
            "first_name": "PostgreSQLIncomplete", "last_name": "Kanku",
            "candidate_data": {}, "target_year_id": year_id,
            "target_class_id": class_id,
        })
        assert incomplete.status_code == 201, incomplete.text
        incomplete_submit = secretary.post(
            f"/admissions/applications/{incomplete.json()['id']}/submit",
            json={"version": incomplete.json()["version"]},
        )
        assert incomplete_submit.status_code == 409, incomplete_submit.text

        to_complete = _application(secretary, year_id, class_id, "PostgreSQLComplement")
        submitted_for_complement = secretary.post(
            f"/admissions/applications/{to_complete['id']}/submit",
            json={"version": to_complete["version"]},
        )
        reviewed_for_complement = secretary.post(
            f"/admissions/applications/{to_complete['id']}/review",
            json={"version": submitted_for_complement.json()["version"]},
        )
        complement = secretary.post(
            f"/admissions/applications/{to_complete['id']}/complement", json={
                "version": reviewed_for_complement.json()["version"],
                "reason": "La famille doit fournir le document manquant.",
            },
        )
        assert complement.status_code == 200, complement.text
        assert complement.json()["status"] == "INCOMPLETE"

        private_application = _application(
            secretary, year_id, class_id, "PostgreSQLDocumentPrive",
        )
        private_bytes = b"%PDF-1.4\nPrivate PostgreSQL test document"
        private_upload = secretary.post(
            f"/admissions/applications/{private_application['id']}/documents", json={
                "category": "Acte de naissance", "title": "Acte",
                "filename": "prive.pdf", "mime_type": "application/pdf",
                "content_base64": base64.b64encode(private_bytes).decode("ascii"),
            },
        )
        assert private_upload.status_code == 201, private_upload.text
        private_document_id = private_upload.json()["id"]
        private_verified = secretary.post(
            f"/admissions/applications/{private_application['id']}/documents/"
            f"{private_document_id}/status", json={"status": "VERIFIED"},
        )
        assert private_verified.status_code == 200, private_verified.text

        to_refuse = private_application
        submitted = secretary.post(
            f"/admissions/applications/{to_refuse['id']}/submit", json={"version": 1},
        )
        reviewed = secretary.post(
            f"/admissions/applications/{to_refuse['id']}/review",
            json={"version": submitted.json()["version"]},
        )
        ready = secretary.post(
            f"/admissions/applications/{to_refuse['id']}/prepare-decision",
            json={"version": reviewed.json()["version"]},
        )
        refused = direction.post(
            f"/admissions/applications/{to_refuse['id']}/refuse", json={
                "version": ready.json()["version"], "reason": "Pièce manquante.",
            },
        )
        assert refused.status_code == 200, refused.text
        blocked_conversion = direction.post(
            f"/admissions/applications/{to_refuse['id']}/convert",
            json={"version": refused.json()["version"]},
        )
        assert blocked_conversion.status_code == 409

        to_cancel = _application(secretary, year_id, class_id, "PostgreSQLAnnule")
        cancelled = secretary.post(
            f"/admissions/applications/{to_cancel['id']}/cancel", json={
                "version": to_cancel["version"], "reason": "Retrait du dossier.",
            },
        )
        assert cancelled.status_code == 200, cancelled.text
        assert direction.post(
            f"/admissions/applications/{to_cancel['id']}/convert",
            json={"version": cancelled.json()["version"]},
        ).status_code == 409

        other_tenant = uuid4()
        other_admin = _client(container, "ADMIN", other_tenant)
        assert other_admin.get(
            f"/admissions/applications/{to_refuse['id']}"
        ).status_code == 404
        private_download = other_admin.get(
            f"/admissions/applications/{private_application['id']}/documents/"
            f"{private_document_id}/download",
        )
        assert private_download.status_code == 404

        expected_readers = {"ADMIN", "DIRECTION", "SECRETARIAT"}
        for role in (
            "ADMIN", "DIRECTION", "SECRETARIAT", "TEACHER",
            "ACCOUNTANT", "CASHIER", "PARENT", "STUDENT",
        ):
            client = _client(container, role, tenant_id)
            assert client.get("/admissions/policy").status_code == (
                200 if role in expected_readers else 403
            ), role
            assert client.get(
                f"/admissions/applications/{to_refuse['id']}"
            ).status_code == (200 if role in expected_readers else 403), role
            assert client.get(
                f"/admissions/applications/{private_application['id']}/documents"
            ).status_code == (200 if role in expected_readers else 403), role
            if role not in expected_readers:
                assert client.get(
                    f"/admissions/applications/{private_application['id']}/documents/"
                    f"{private_document_id}/download"
                ).status_code == 403, role

        claims = JwtService(secret_key=TEST_JWT_SECRET).decode_token(
            admin.headers["Authorization"].removeprefix("Bearer "),
        )
        now = datetime.now(timezone.utc)
        expired_token = jwt.encode({
            "sub": claims["sub"], "role": "ADMIN", "tenant_id": str(tenant_id),
            "type": "access", "iat": int((now - timedelta(minutes=5)).timestamp()),
            "exp": int((now - timedelta(minutes=1)).timestamp()),
        }, TEST_JWT_SECRET, algorithm="HS256")
        expired_client = TestClient(create_app(container))
        expired_client.headers.update({"Authorization": f"Bearer {expired_token}"})
        expired_response = expired_client.get("/admissions/policy")
        assert expired_response.status_code == 401
        assert TEST_JWT_SECRET not in expired_response.text
    finally:
        container._database.close()


def test_postgresql_concurrent_conversion_is_idempotent(monkeypatch):
    container = _container(monkeypatch)
    try:
        tenant_id = uuid4()
        admin = _client(container, "ADMIN", tenant_id)
        direction_one = _client(container, "DIRECTION", tenant_id)
        direction_two = _client(container, "DIRECTION", tenant_id)
        secretary = _client(container, "SECRETARIAT", tenant_id)
        year_id, class_id = _school(admin)
        _policy(admin, year_id, class_id)
        application = _application(secretary, year_id, class_id, "PostgreSQLConcurrence")
        app_id = application["id"]
        submitted = secretary.post(
            f"/admissions/applications/{app_id}/submit", json={"version": 1},
        )
        reviewed = secretary.post(
            f"/admissions/applications/{app_id}/review",
            json={"version": submitted.json()["version"]},
        )
        ready = secretary.post(
            f"/admissions/applications/{app_id}/prepare-decision",
            json={"version": reviewed.json()["version"]},
        )
        accepted = direction_one.post(
            f"/admissions/applications/{app_id}/accept", json={
                "version": ready.json()["version"], "reason": "Dossier conforme.",
            },
        )
        resolved = direction_one.post(
            f"/admissions/applications/{app_id}/resolve-identity", json={
                "version": accepted.json()["version"],
                "confirm_new_student": True, "reason": "Identité vérifiée.",
            },
        )
        version = resolved.json()["version"]
        barrier = Barrier(2)

        def convert(client: TestClient):
            barrier.wait(timeout=10)
            return client.post(
                f"/admissions/applications/{app_id}/convert", json={"version": version},
            )

        with ThreadPoolExecutor(max_workers=2) as executor:
            responses = list(executor.map(convert, (direction_one, direction_two)))

        assert [response.status_code for response in responses] == [200, 200]
        assert sorted(response.json()["already_converted"] for response in responses) == [
            False, True,
        ]
        with container._database.connect() as connection:
            for table in ("students", "enrollments", "student_assignments"):
                assert connection.execute(
                    f"SELECT COUNT(*) FROM {table} WHERE tenant_id=?",
                    (str(tenant_id),),
                ).fetchone()[0] == 1
            conversion_events = connection.execute(
                "SELECT COUNT(*) FROM admission_application_audit "
                "WHERE tenant_id=? AND application_id=? AND action='CONVERTED'",
                (str(tenant_id), app_id),
            ).fetchone()[0]
            orphan_assignments = connection.execute(
                """SELECT COUNT(*) FROM student_assignments sa
                   LEFT JOIN enrollments e ON e.tenant_id=sa.tenant_id
                       AND e.student_id=sa.student_id
                       AND e.academic_year_id=sa.academic_year_id
                       AND e.academic_class_id=sa.academic_class_id
                   WHERE sa.tenant_id=? AND e.id IS NULL""",
                (str(tenant_id),),
            ).fetchone()[0]
        assert conversion_events == 1
        assert orphan_assignments == 0
        replay = direction_one.post(
            f"/admissions/applications/{app_id}/convert", json={"version": 1},
        )
        assert replay.status_code == 200
        assert replay.json()["already_converted"] is True
    finally:
        container._database.close()
