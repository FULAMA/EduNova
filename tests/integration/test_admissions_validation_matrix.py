import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from src.identity.domain.entities.user import User
from src.infrastructure.repositories.sqlite_enrollment_repository import SQLiteEnrollmentRepository
from src.infrastructure.repositories.sqlite_student_repository import SQLiteStudentRepository
from src.infrastructure.repositories.sqlite_student_document_repository import SQLiteStudentDocumentRepository
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership


OTHER_TENANT_ID = UUID("00000000-0000-0000-0000-000000000092")


def client_for(
    container: ApplicationContainer, role: str, tenant_id=TEST_TENANT_ID, *,
    raise_server_exceptions: bool = True,
) -> TestClient:
    user = User(uuid4(), f"{role.lower()}-{uuid4().hex[:10]}@example.test", "hash", role)
    container._user_repository().save(user)
    seed_membership(container, user.id, tenant_id=tenant_id, role=role)
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id, role=role, tenant_id=tenant_id,
    )
    client = TestClient(
        create_app(container), raise_server_exceptions=raise_server_exceptions,
    )
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client


def configure_school(
    admin: TestClient, *, expiration_days: int | None = None,
) -> tuple[str, str]:
    year = admin.post("/academic-years", json={
        "label": "2026-2027",
        "start_date": "2026-09-01", "end_date": "2027-06-30",
    })
    assert year.status_code == 201, year.text
    year_id = year.json()["id"]
    assert admin.post(f"/academic-years/{year_id}/activate").status_code == 200
    academic_class = admin.post("/classes", json={"name": f"7e année {uuid4().hex[:5]}"})
    assert academic_class.status_code == 201, academic_class.text
    class_id = academic_class.json()["id"]
    policy = admin.put("/admissions/policy", json={
        "required_fields": [],
        "document_rules": [{
            "category": "Acte", "required": False,
            "mime_types": ["application/pdf"], "max_bytes": 4096,
        }],
        "allowed_year_ids": [year_id], "allowed_class_ids": [class_id],
        "review_days": 14, "complement_days": 7, "expiration_days": expiration_days,
    })
    assert policy.status_code == 200, policy.text
    return year_id, class_id


def create_application(
    client: TestClient, year_id: str, class_id: str, *,
    first_name: str | None = None, last_name: str | None = None,
):
    return client.post("/admissions/applications", json={
        "first_name": first_name or f"Aline-{uuid4().hex[:5]}",
        "last_name": last_name or "Mbuyi",
        "candidate_data": {"guardian_name": "Jean Mbuyi"},
        "target_year_id": year_id, "target_class_id": class_id,
    })


def prepare_for_decision(
    secretary: TestClient, year_id: str, class_id: str,
):
    created = create_application(secretary, year_id, class_id)
    assert created.status_code == 201, created.text
    application = created.json()
    app_id = application["id"]
    for action, version in (("submit", 1), ("review", 2), ("prepare-decision", 3)):
        response = secretary.post(
            f"/admissions/applications/{app_id}/{action}", json={"version": version},
        )
        assert response.status_code == 200, response.text
    return secretary.get(f"/admissions/applications/{app_id}").json()


def advance_to_ready(
    secretary: TestClient, direction: TestClient, year_id: str, class_id: str,
):
    application = prepare_for_decision(secretary, year_id, class_id)
    app_id = application["id"]
    accepted = direction.post(f"/admissions/applications/{app_id}/accept", json={
        "version": application["version"], "reason": "Dossier complet.",
    })
    assert accepted.status_code == 200, accepted.text
    return accepted.json()


def test_http_rejects_invalid_targets_stale_versions_and_cancelled_conversion():
    container = ApplicationContainer(database_path=":memory:")
    admin = client_for(container, "ADMIN")
    secretary = client_for(container, "SECRETARIAT")
    year_id, class_id = configure_school(admin)

    invalid_class = create_application(secretary, year_id, str(uuid4()))
    assert invalid_class.status_code == 409
    invalid_option = secretary.post("/admissions/applications", json={
        "first_name": "Aline", "last_name": "Mbuyi",
        "candidate_data": {"guardian_name": "Jean Mbuyi"},
        "target_year_id": year_id, "target_class_id": class_id,
        "target_option_id": str(uuid4()),
    })
    assert invalid_option.status_code == 409

    created = create_application(secretary, year_id, class_id)
    assert created.status_code == 201, created.text
    app_id = created.json()["id"]
    before_acceptance = admin.post(
        f"/admissions/applications/{app_id}/convert", json={"version": 1},
    )
    assert before_acceptance.status_code == 409
    stale = secretary.post(f"/admissions/applications/{app_id}/submit", json={"version": 2})
    assert stale.status_code == 409
    submitted = secretary.post(f"/admissions/applications/{app_id}/submit", json={"version": 1})
    assert submitted.status_code == 200, submitted.text
    replay = secretary.post(f"/admissions/applications/{app_id}/submit", json={"version": 1})
    assert replay.status_code == 409

    cancelled = secretary.post(f"/admissions/applications/{app_id}/cancel", json={
        "version": 2, "reason": "Le parent retire la candidature.",
    })
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "CANCELLED"
    conversion = admin.post(f"/admissions/applications/{app_id}/convert", json={"version": 3})
    assert conversion.status_code == 409
    history = admin.get(f"/admissions/applications/{app_id}/history")
    assert history.status_code == 200
    assert history.json()[-1]["action"] == "CANCELLED"


def test_http_expiration_and_refusal_are_policy_gated_and_terminal():
    container = ApplicationContainer(database_path=":memory:")
    admin = client_for(container, "ADMIN")
    direction = client_for(container, "DIRECTION")
    secretary = client_for(container, "SECRETARIAT")
    year_id, class_id = configure_school(admin, expiration_days=1)

    created = create_application(secretary, year_id, class_id)
    app_id = created.json()["id"]
    assert secretary.post(f"/admissions/applications/{app_id}/submit", json={"version": 1}).status_code == 200
    old_time = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    with container._database.connect() as connection:
        connection.execute(
            "UPDATE admission_applications SET submitted_at=? WHERE tenant_id=? AND id=?",
            (old_time, str(TEST_TENANT_ID), app_id),
        )
    expired = admin.post("/admissions/applications/expire-overdue")
    assert expired.status_code == 200, expired.text
    assert expired.json()["expired_count"] == 1
    assert admin.get(f"/admissions/applications/{app_id}").json()["status"] == "EXPIRED"
    assert admin.post(f"/admissions/applications/{app_id}/convert", json={"version": 3}).status_code == 409

    ready = prepare_for_decision(secretary, year_id, class_id)
    app_id = ready["id"]
    missing_reason = direction.post(f"/admissions/applications/{app_id}/refuse", json={
        "version": ready["version"], "reason": "",
    })
    assert missing_reason.status_code == 422
    refused = direction.post(f"/admissions/applications/{app_id}/refuse", json={
        "version": ready["version"], "reason": "Dossier incomplet après examen.",
    })
    assert refused.status_code == 200, refused.text
    assert refused.json()["status"] == "REFUSED"
    assert refused.json()["decision_reason"] == "Dossier incomplet après examen."
    assert direction.post(f"/admissions/applications/{app_id}/convert", json={
        "version": refused.json()["version"],
    }).status_code == 409


def test_http_identity_resolution_is_tenant_scoped_and_requires_duplicate_review():
    container = ApplicationContainer(database_path=":memory:")
    admin = client_for(container, "ADMIN")
    direction = client_for(container, "DIRECTION")
    secretary = client_for(container, "SECRETARIAT")
    foreign_admin = client_for(container, "ADMIN", OTHER_TENANT_ID)
    year_id, class_id = configure_school(admin)

    created = create_application(secretary, year_id, class_id, first_name="Aline", last_name="Mbuyi")
    app_id = created.json()["id"]
    assert foreign_admin.get(f"/admissions/applications/{app_id}").status_code == 404
    sample_document = {
        "category": "Acte", "title": "Document", "filename": "acte.pdf",
        "mime_type": "application/pdf", "content_base64": base64.b64encode(b"%PDF-test").decode(),
    }
    assert foreign_admin.post(
        f"/admissions/applications/{app_id}/documents", json=sample_document,
    ).status_code == 404

    foreign_student = foreign_admin.post("/students", json={
        "first_name": "Aline", "last_name": "Mbuyi",
        "registration_number": "OTHER-TENANT-001",
    })
    assert foreign_student.status_code == 201, foreign_student.text
    ready = advance_to_ready(secretary, direction, year_id, class_id)
    app_id = ready["id"]
    foreign_match = direction.post(f"/admissions/applications/{app_id}/resolve-identity", json={
        "version": ready["version"], "student_id": foreign_student.json()["id"],
        "confirm_new_student": False, "reason": "Vérification de l’identité.",
    })
    assert foreign_match.status_code == 404

    same_tenant_student = admin.post("/students", json={
        "first_name": "Aline", "last_name": "Autre",
        "registration_number": "SAME-TENANT-001",
    })
    assert same_tenant_student.status_code == 201, same_tenant_student.text
    mismatched_name = direction.post(f"/admissions/applications/{app_id}/resolve-identity", json={
        "version": ready["version"], "student_id": same_tenant_student.json()["id"],
        "confirm_new_student": False, "reason": "Vérification de l’identité.",
    })
    assert mismatched_name.status_code == 409

    existing_homonym = admin.post("/students", json={
        "first_name": "Aline", "last_name": "Mbuyi",
        "registration_number": "SAME-TENANT-002",
    })
    assert existing_homonym.status_code == 201, existing_homonym.text
    unconfirmed_new = direction.post(f"/admissions/applications/{app_id}/resolve-identity", json={
        "version": ready["version"], "confirm_new_student": True, "reason": "",
    })
    assert unconfirmed_new.status_code == 422
    confirmed_new = direction.post(f"/admissions/applications/{app_id}/resolve-identity", json={
        "version": ready["version"], "confirm_new_student": True,
        "reason": "Homonyme vérifié, il s’agit d’un autre candidat.",
    })
    assert confirmed_new.status_code == 200, confirmed_new.text
    assert confirmed_new.json()["create_new_confirmed_by"] is not None


def test_http_conversion_rolls_back_student_written_before_enrollment_failure(monkeypatch):
    container = ApplicationContainer(database_path=":memory:")
    admin = client_for(container, "ADMIN")
    direction = client_for(container, "DIRECTION")
    secretary = client_for(container, "SECRETARIAT")
    year_id, class_id = configure_school(admin)
    ready = advance_to_ready(secretary, direction, year_id, class_id)
    app_id = ready["id"]
    resolved = direction.post(f"/admissions/applications/{app_id}/resolve-identity", json={
        "version": ready["version"], "confirm_new_student": True,
        "reason": "Aucun élève existant ne correspond.",
    })
    assert resolved.status_code == 200, resolved.text

    original_insert = SQLiteStudentRepository.insert_student

    def fail_after_student_insert(connection, student):
        original_insert(connection, student)
        raise RuntimeError("synthetic failure after student insert")

    with monkeypatch.context() as patch:
        patch.setattr(
            SQLiteStudentRepository, "insert_student", staticmethod(fail_after_student_insert),
        )
        failed = direction.post(f"/admissions/applications/{app_id}/convert", json={
            "version": resolved.json()["version"],
        })
        assert failed.status_code == 503
    with container._database.connect() as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM students WHERE tenant_id=?", (str(TEST_TENANT_ID),),
        ).fetchone()[0] == 0
        assert connection.execute(
            "SELECT COUNT(*) FROM enrollments WHERE tenant_id=?", (str(TEST_TENANT_ID),),
        ).fetchone()[0] == 0
        state = connection.execute(
            "SELECT status,converted_at FROM admission_applications WHERE id=?", (app_id,),
        ).fetchone()
        assert state["status"] == "ACCEPTED" and state["converted_at"] is None

    converted = direction.post(f"/admissions/applications/{app_id}/convert", json={
        "version": resolved.json()["version"],
    })
    assert converted.status_code == 200, converted.text
    replay = direction.post(f"/admissions/applications/{app_id}/convert", json={"version": 1})
    assert replay.status_code == 200 and replay.json()["already_converted"] is True
    with container._database.connect() as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM students WHERE tenant_id=?", (str(TEST_TENANT_ID),),
        ).fetchone()[0] == 1
        assert connection.execute(
            "SELECT COUNT(*) FROM enrollments WHERE tenant_id=?", (str(TEST_TENANT_ID),),
        ).fetchone()[0] == 1
        assert connection.execute(
            "SELECT COUNT(*) FROM student_assignments WHERE tenant_id=?", (str(TEST_TENANT_ID),),
        ).fetchone()[0] == 1


def test_http_concurrent_conversion_returns_one_creation_and_one_idempotent_replay(tmp_path):
    container = ApplicationContainer(
        database_path=tmp_path / "admissions-concurrent-conversion.sqlite3",
    )
    admin = client_for(container, "ADMIN")
    direction_one = client_for(container, "DIRECTION")
    direction_two = client_for(container, "DIRECTION")
    secretary = client_for(container, "SECRETARIAT")
    year_id, class_id = configure_school(admin)
    accepted = advance_to_ready(secretary, direction_one, year_id, class_id)
    app_id = accepted["id"]
    resolved = direction_one.post(f"/admissions/applications/{app_id}/resolve-identity", json={
        "version": accepted["version"], "confirm_new_student": True,
        "reason": "Aucun élève existant ne correspond.",
    })
    assert resolved.status_code == 200, resolved.text

    barrier = Barrier(2)

    def convert(client: TestClient):
        barrier.wait(timeout=10)
        return client.post(f"/admissions/applications/{app_id}/convert", json={
            "version": resolved.json()["version"],
        })

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(convert, (direction_one, direction_two)))
    assert [response.status_code for response in responses] == [200, 200]
    assert sorted(response.json()["already_converted"] for response in responses) == [False, True]
    with container._database.connect() as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM students WHERE tenant_id=?", (str(TEST_TENANT_ID),),
        ).fetchone()[0] == 1
        assert connection.execute(
            "SELECT COUNT(*) FROM enrollments WHERE tenant_id=?", (str(TEST_TENANT_ID),),
        ).fetchone()[0] == 1
        assert connection.execute(
            "SELECT COUNT(*) FROM student_assignments WHERE tenant_id=?", (str(TEST_TENANT_ID),),
        ).fetchone()[0] == 1


def test_http_conversion_rolls_back_student_and_enrollment_when_assignment_fails(monkeypatch):
    container = ApplicationContainer(database_path=":memory:")
    admin = client_for(container, "ADMIN")
    direction = client_for(container, "DIRECTION")
    secretary = client_for(container, "SECRETARIAT")
    year_id, class_id = configure_school(admin)
    accepted = advance_to_ready(secretary, direction, year_id, class_id)
    app_id = accepted["id"]
    resolved = direction.post(f"/admissions/applications/{app_id}/resolve-identity", json={
        "version": accepted["version"], "confirm_new_student": True,
        "reason": "Aucun élève existant ne correspond.",
    })
    assert resolved.status_code == 200, resolved.text

    def fail_at_assignment(connection, enrollment, _assignment):
        connection.execute(
            """INSERT INTO enrollments
               (id,tenant_id,student_id,academic_year_id,academic_class_id,enrollment_date,end_date,
                status,previous_establishment,previous_class,transfer_reason)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (str(enrollment.id), str(enrollment.tenant_id), str(enrollment.student_id),
             str(enrollment.academic_year_id), str(enrollment.academic_class_id),
             enrollment.enrollment_date.isoformat(),
             enrollment.end_date.isoformat() if enrollment.end_date else None,
             enrollment.status.value, enrollment.previous_establishment,
             enrollment.previous_class, enrollment.transfer_reason),
        )
        raise RuntimeError("synthetic assignment failure after enrollment write")

    with monkeypatch.context() as patch:
        patch.setattr(
            SQLiteEnrollmentRepository, "insert_enrollment_assignment",
            staticmethod(fail_at_assignment),
        )
        failed = direction.post(f"/admissions/applications/{app_id}/convert", json={
            "version": resolved.json()["version"],
        })
        assert failed.status_code == 503
    with container._database.connect() as connection:
        for table in ("students", "enrollments", "student_assignments"):
            assert connection.execute(
                f"SELECT COUNT(*) FROM {table} WHERE tenant_id=?", (str(TEST_TENANT_ID),),
            ).fetchone()[0] == 0
        state = connection.execute(
            "SELECT status,converted_at FROM admission_applications WHERE id=?", (app_id,),
        ).fetchone()
        assert state["status"] == "ACCEPTED" and state["converted_at"] is None


def test_http_conversion_rolls_back_all_writes_when_conversion_marker_fails():
    container = ApplicationContainer(database_path=":memory:")
    admin = client_for(container, "ADMIN")
    direction = client_for(container, "DIRECTION", raise_server_exceptions=False)
    secretary = client_for(container, "SECRETARIAT")
    year_id, class_id = configure_school(admin)
    accepted = advance_to_ready(secretary, direction, year_id, class_id)
    app_id = accepted["id"]
    resolved = direction.post(f"/admissions/applications/{app_id}/resolve-identity", json={
        "version": accepted["version"], "confirm_new_student": True,
        "reason": "Aucun élève existant ne correspond.",
    })
    assert resolved.status_code == 200, resolved.text
    with container._database.connect() as connection:
        connection.execute("""
            CREATE TRIGGER fail_conversion_marker
            BEFORE UPDATE OF converted_at ON admission_applications
            WHEN NEW.converted_at IS NOT NULL
            BEGIN SELECT RAISE(ABORT, 'synthetic conversion marker failure'); END
        """)
    failed = direction.post(f"/admissions/applications/{app_id}/convert", json={
        "version": resolved.json()["version"],
    })
    assert failed.status_code == 500
    with container._database.connect() as connection:
        for table in ("students", "enrollments", "student_assignments"):
            assert connection.execute(
                f"SELECT COUNT(*) FROM {table} WHERE tenant_id=?", (str(TEST_TENANT_ID),),
            ).fetchone()[0] == 0
        state = connection.execute(
            "SELECT status,converted_at FROM admission_applications WHERE id=?", (app_id,),
        ).fetchone()
        assert state["status"] == "ACCEPTED" and state["converted_at"] is None
        connection.execute("DROP TRIGGER fail_conversion_marker")

    retry = direction.post(f"/admissions/applications/{app_id}/convert", json={
        "version": resolved.json()["version"],
    })
    assert retry.status_code == 200, retry.text
    assert retry.json()["already_converted"] is False


def test_document_crypto_storage_errors_and_invalid_uploads_fail_closed(monkeypatch):
    monkeypatch.setenv(
        "EDUNOVA_DOCUMENT_ENCRYPTION_KEY",
        base64.urlsafe_b64encode(bytes(range(32))).decode("ascii"),
    )
    container = ApplicationContainer(database_path=":memory:")
    admin = client_for(container, "ADMIN")
    secretary = client_for(container, "SECRETARIAT", raise_server_exceptions=False)
    year_id, class_id = configure_school(admin)
    created = create_application(secretary, year_id, class_id)
    app_id = created.json()["id"]
    valid_content = base64.b64encode(b"%PDF-test").decode("ascii")
    payload = {
        "category": "Acte", "title": "Acte", "filename": "acte.pdf",
        "mime_type": "application/pdf", "content_base64": valid_content,
    }

    invalid_base64 = {**payload, "content_base64": "%%%%"}
    assert secretary.post(
        f"/admissions/applications/{app_id}/documents", json=invalid_base64,
    ).status_code == 422
    assert secretary.post(
        f"/admissions/applications/{app_id}/documents",
        json={**payload, "content_base64": ""},
    ).status_code == 422
    wrong_signature = {**payload, "content_base64": base64.b64encode(b"not a PDF").decode()}
    assert secretary.post(
        f"/admissions/applications/{app_id}/documents", json=wrong_signature,
    ).status_code == 415

    with container._database.connect() as connection:
        connection.execute("""
            CREATE TRIGGER fail_document_storage
            BEFORE INSERT ON admission_documents
            BEGIN SELECT RAISE(ABORT, 'synthetic document storage failure'); END
        """)
    storage_failure = secretary.post(
        f"/admissions/applications/{app_id}/documents", json=payload,
    )
    assert storage_failure.status_code == 500
    with container._database.connect() as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM admission_documents WHERE tenant_id=?",
            (str(TEST_TENANT_ID),),
        ).fetchone()[0] == 0
        connection.execute("DROP TRIGGER fail_document_storage")

    class FailingCipher:
        def encrypt(self, *_args):
            raise RuntimeError("synthetic encryption failure")

        def decrypt(self, *_args):
            raise RuntimeError("synthetic decryption failure")

    with monkeypatch.context() as patch:
        patch.setattr(
            SQLiteStudentDocumentRepository, "cipher", staticmethod(lambda: FailingCipher()),
        )
        encryption_failure = secretary.post(
            f"/admissions/applications/{app_id}/documents", json=payload,
        )
        assert encryption_failure.status_code == 503
        assert encryption_failure.json()["detail"] == (
            "Le service de chiffrement des pièces est indisponible."
        )
    with container._database.connect() as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM admission_documents WHERE tenant_id=?", (str(TEST_TENANT_ID),),
        ).fetchone()[0] == 0

    uploaded = secretary.post(f"/admissions/applications/{app_id}/documents", json=payload)
    assert uploaded.status_code == 201, uploaded.text
    document_id = uploaded.json()["id"]
    with monkeypatch.context() as patch:
        patch.setattr(
            SQLiteStudentDocumentRepository, "cipher", staticmethod(lambda: FailingCipher()),
        )
        decryption_failure = secretary.get(
            f"/admissions/applications/{app_id}/documents/{document_id}/download",
        )
        assert decryption_failure.status_code == 503


def test_admission_permissions_are_enforced_for_all_eight_profiles():
    container = ApplicationContainer(database_path=":memory:")
    clients = {
        role: client_for(container, role)
        for role in (
            "ADMIN", "DIRECTION", "SECRETARIAT", "TEACHER",
            "ACCOUNTANT", "CASHIER", "PARENT", "STUDENT",
        )
    }
    admin = clients["ADMIN"]
    year_id, class_id = configure_school(admin)
    created = create_application(admin, year_id, class_id)
    assert created.status_code == 201, created.text
    app_id = created.json()["id"]
    content = base64.b64encode(b"%PDF-test").decode()
    doc_payload = {
        "category": "Acte", "title": "Acte", "filename": "acte.pdf",
        "mime_type": "application/pdf", "content_base64": content,
    }
    application_readers = {"ADMIN", "DIRECTION", "SECRETARIAT"}
    policy_managers = {"ADMIN", "DIRECTION"}
    for role, client in clients.items():
        assert client.get("/admissions/policy").status_code == (
            200 if role in application_readers else 403
        )
        assert client.get(f"/admissions/applications/{app_id}").status_code == (
            200 if role in application_readers else 403
        )

        policy_update = client.put("/admissions/policy", json={
            "required_fields": [], "document_rules": [],
            "allowed_year_ids": [year_id], "allowed_class_ids": [class_id],
            "review_days": 14, "complement_days": 7, "expiration_days": None,
        })
        assert policy_update.status_code == (200 if role in policy_managers else 403)

        new_application = create_application(
            client, year_id, class_id, first_name=f"Candidate-{role}",
        )
        assert new_application.status_code == (
            201 if role in application_readers else 403
        )

        nonexistent_id = str(uuid4())
        for action, body in (
            ("accept", {"version": 1, "reason": "Décision de test."}),
            ("refuse", {"version": 1, "reason": "Décision de test."}),
            ("convert", {"version": 1}),
        ):
            response = client.post(
                f"/admissions/applications/{nonexistent_id}/{action}", json=body,
            )
            assert response.status_code == (404 if role in policy_managers else 403)

        upload = client.post(
            f"/admissions/applications/{nonexistent_id}/documents", json=doc_payload,
        )
        assert upload.status_code == (404 if role in application_readers else 403)

        verify = client.post(
            f"/admissions/applications/{nonexistent_id}/documents/{uuid4()}/status",
            json={"status": "VERIFIED"},
        )
        assert verify.status_code == (404 if role in application_readers else 403)

