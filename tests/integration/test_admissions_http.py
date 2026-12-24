import base64
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from src.identity.domain.entities.user import User
from src.infrastructure.repositories.sqlite_enrollment_repository import SQLiteEnrollmentRepository
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership


OTHER_TENANT_ID = UUID("00000000-0000-0000-0000-000000000091")


def client_for(container: ApplicationContainer, role: str, tenant_id=TEST_TENANT_ID) -> TestClient:
    user = User(uuid4(), f"{role.lower()}-{uuid4().hex[:8]}@example.test", "hashed-password", role)
    container._user_repository().save(user)
    seed_membership(container, user.id, tenant_id=tenant_id, role=role)
    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id, role=role, tenant_id=tenant_id,
    )
    client = TestClient(create_app(container))
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client


def configure_school(client: TestClient) -> tuple[str, str]:
    year = client.post("/academic-years", json={
        "label": "2026-2027", "start_date": "2026-09-01", "end_date": "2027-06-30",
    })
    assert year.status_code == 201, year.text
    activated = client.post(f"/academic-years/{year.json()['id']}/activate")
    assert activated.status_code == 200, activated.text
    assert activated.json()["status"] == "ACTIVE", activated.text
    academic_class = client.post("/classes", json={"name": "7e année"})
    assert academic_class.status_code == 201, academic_class.text
    return year.json()["id"], academic_class.json()["id"]


def test_secretariat_can_prepare_but_only_direction_can_decide_and_convert(monkeypatch):
    monkeypatch.setenv("EDUNOVA_DOCUMENT_ENCRYPTION_KEY", base64.urlsafe_b64encode(bytes(range(32))).decode("ascii"))
    container = ApplicationContainer(database_path=":memory:")
    admin = client_for(container, "ADMIN")
    direction = client_for(container, "DIRECTION")
    secretary = client_for(container, "SECRETARIAT")
    year_id, class_id = configure_school(admin)
    stored_year = container._academic_year_repository().find_by_id(UUID(year_id), TEST_TENANT_ID)
    assert stored_year is not None and stored_year.status.value == "ACTIVE"
    assert any(item["id"] == year_id and item["status"] == "ACTIVE" for item in admin.get("/academic-years").json())
    invitation = admin.post("/hr/invitations", json={
        "email": "new-secretary@example.test", "role": "SECRETARIAT", "expires_in_hours": 72,
    })
    assert invitation.status_code == 201, invitation.text
    policy = admin.put("/admissions/policy", json={
        "required_fields": ["birth_date", "guardian_name"],
        "document_rules": [{"category": "Acte de naissance", "required": True,
                            "mime_types": ["application/pdf"], "max_bytes": 1048576}],
        "allowed_year_ids": [year_id], "allowed_class_ids": [class_id],
        "review_days": 14, "complement_days": 7, "expiration_days": 30,
    })
    assert policy.status_code == 200, policy.text
    assert secretary.get("/admissions/options").json() == {
        "years": [{"id": year_id, "label": "2026-2027"}],
        "classes": [{"id": class_id, "name": "7e année", "options": []}],
    }
    assert secretary.get("/classes").status_code == 403
    invalid_date = secretary.post("/admissions/applications", json={
        "first_name": "Aline", "last_name": "Mbuyi",
        "candidate_data": {"birth_date": "2014-02-30", "guardian_name": "Jean Mbuyi"},
        "target_year_id": year_id, "target_class_id": class_id,
    })
    assert invalid_date.status_code == 422

    application = secretary.post("/admissions/applications", json={
        "first_name": "Aline", "last_name": "Mbuyi",
        "candidate_data": {"birth_date": "2014-02-11", "guardian_name": "Jean Mbuyi"},
        "target_year_id": year_id, "target_class_id": class_id,
    })
    assert application.status_code == 201, application.text
    app_id = application.json()["id"]
    duplicate_application = secretary.post("/admissions/applications", json={
        "first_name": "Aline", "last_name": "Mbuyi",
        "candidate_data": {"birth_date": "2014-02-11", "guardian_name": "Jean Mbuyi"},
        "target_year_id": year_id, "target_class_id": class_id,
    })
    assert duplicate_application.status_code == 409
    submitted = secretary.post(f"/admissions/applications/{app_id}/submit", json={"version": 1})
    assert submitted.status_code == 200, submitted.text
    reviewed = secretary.post(f"/admissions/applications/{app_id}/review", json={"version": 2})
    assert reviewed.json()["status"] == "UNDER_REVIEW"
    incomplete = secretary.post(f"/admissions/applications/{app_id}/complement", json={
        "version": 3, "reason": "Joindre l’acte de naissance.",
    })
    assert incomplete.json()["status"] == "INCOMPLETE"
    resumed = secretary.post(f"/admissions/applications/{app_id}/resume-review", json={"version": 4})
    assert resumed.json()["status"] == "UNDER_REVIEW"

    file_content = b"%PDF-1.4\nEduNova synthetic admission test"
    bad_signature = secretary.post(f"/admissions/applications/{app_id}/documents", json={
        "category": "Acte de naissance", "title": "acte.pdf", "filename": "acte.pdf",
        "mime_type": "application/pdf", "content_base64": base64.b64encode(b"not a pdf").decode(),
    })
    assert bad_signature.status_code == 415
    with monkeypatch.context() as patch:
        patch.delenv("EDUNOVA_DOCUMENT_ENCRYPTION_KEY")
        no_key = secretary.post(f"/admissions/applications/{app_id}/documents", json={
            "category": "Acte de naissance", "title": "acte.pdf", "filename": "acte.pdf",
            "mime_type": "application/pdf", "content_base64": base64.b64encode(file_content).decode(),
        })
        assert no_key.status_code == 503
    oversized_content = b"%PDF-1.4\n" + b"x" * (1024 * 1024)
    too_large = secretary.post(f"/admissions/applications/{app_id}/documents", json={
        "category": "Acte de naissance", "title": "acte-large.pdf", "filename": "acte-large.pdf",
        "mime_type": "application/pdf", "content_base64": base64.b64encode(oversized_content).decode(),
    })
    assert too_large.status_code == 413
    upload = secretary.post(f"/admissions/applications/{app_id}/documents", json={
        "category": "Acte de naissance", "title": "acte.pdf", "filename": "..\\acte.pdf",
        "mime_type": "application/pdf", "content_base64": base64.b64encode(file_content).decode(),
    })
    assert upload.status_code == 201, upload.text
    document_id = upload.json()["id"]
    assert "content" not in upload.json()
    assert secretary.get(f"/admissions/applications/{app_id}/documents/{document_id}/download").content == file_content
    not_ready = secretary.post(f"/admissions/applications/{app_id}/prepare-decision", json={"version": 5})
    assert not_ready.status_code == 409
    requested_replacement = secretary.post(f"/admissions/applications/{app_id}/documents/{document_id}/status", json={
        "status": "REPLACEMENT_REQUESTED", "reason": "La copie est trop peu lisible.",
    })
    assert requested_replacement.status_code == 200
    old_document_id = document_id
    replacement = secretary.post(f"/admissions/applications/{app_id}/documents", json={
        "category": "Acte de naissance", "title": "acte-lisible.pdf", "filename": "acte-lisible.pdf",
        "mime_type": "application/pdf", "content_base64": base64.b64encode(file_content).decode(),
        "replaces_document_id": old_document_id,
    })
    assert replacement.status_code == 201, replacement.text
    document_id = replacement.json()["id"]
    assert secretary.get(f"/admissions/applications/{app_id}/documents/{old_document_id}/download").status_code == 404
    verified = secretary.post(f"/admissions/applications/{app_id}/documents/{document_id}/status", json={"status": "VERIFIED"})
    assert verified.status_code == 200, verified.text
    ready = secretary.post(f"/admissions/applications/{app_id}/prepare-decision", json={"version": 5})
    assert ready.status_code == 200, ready.text
    assert ready.json()["status"] == "READY_FOR_DECISION"
    for action in ("accept", "refuse", "convert"):
        denied = secretary.post(f"/admissions/applications/{app_id}/{action}", json={
            "version": 6, "reason": "La décision est réservée à la direction.",
        })
        assert denied.status_code == 403, (action, denied.text)

    manager_roles = {
        "ADMIN": 200, "DIRECTION": 200, "SECRETARIAT": 200,
        "PROF": 403, "ACCOUNTANT": 403, "CASHIER": 403,
        "PARENT": 403, "STUDENT": 403,
    }
    for role, expected in manager_roles.items():
        client = admin if role == "ADMIN" else direction if role == "DIRECTION" else secretary if role == "SECRETARIAT" else client_for(container, role)
        assert client.get("/admissions/policy").status_code == expected, role
    cashier = client_for(container, "CASHIER")
    assert cashier.get(f"/admissions/applications/{app_id}/documents").status_code == 403

    other_admin = client_for(container, "ADMIN", OTHER_TENANT_ID)
    assert other_admin.get(f"/admissions/applications/{app_id}").status_code == 404
    assert other_admin.get(f"/admissions/applications/{app_id}/documents/{document_id}/download").status_code == 404

    accepted = direction.post(f"/admissions/applications/{app_id}/accept", json={
        "version": 6, "reason": "Dossier complet et conditions remplies.",
    })
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["status"] == "ACCEPTED"
    resolved = direction.post(f"/admissions/applications/{app_id}/resolve-identity", json={
        "version": 7, "confirm_new_student": True, "reason": "Aucun homonyme actif trouvé.",
    })
    assert resolved.status_code == 200, resolved.text

    def fail_enrollment(*_args, **_kwargs):
        raise RuntimeError("synthetic enrollment failure")

    with monkeypatch.context() as patch:
        patch.setattr(SQLiteEnrollmentRepository, "insert_enrollment_assignment", staticmethod(fail_enrollment))
        failed_conversion = direction.post(f"/admissions/applications/{app_id}/convert", json={"version": 8})
        assert failed_conversion.status_code == 503
    with container._database.connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM students WHERE tenant_id=?", (str(TEST_TENANT_ID),)).fetchone()[0] == 0
        state = connection.execute("SELECT status,converted_at FROM admission_applications WHERE id=?", (app_id,)).fetchone()
        assert state["status"] == "ACCEPTED" and state["converted_at"] is None

    converted = direction.post(f"/admissions/applications/{app_id}/convert", json={"version": 8})
    assert converted.status_code == 200, converted.text
    result = converted.json()
    assert result["already_converted"] is False
    assert result["application"]["converted_student_id"] == result["student_id"]
    assert direction.post(f"/admissions/applications/{app_id}/convert", json={"version": 1}).json()["already_converted"] is True
    with container._database.connect() as connection:
        student = connection.execute("SELECT birth_date FROM students WHERE id=?", (result["student_id"],)).fetchone()
        assert student["birth_date"] == "2014-02-11"
        assert connection.execute("SELECT COUNT(*) FROM enrollments WHERE id=?", (result["enrollment_id"],)).fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM student_assignments WHERE id=?", (result["assignment_id"],)).fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM admission_application_audit WHERE application_id=?", (app_id,)).fetchone()[0] >= 9

    history = direction.get(f"/admissions/applications/{app_id}/history")
    assert history.status_code == 200
    assert [event["action"] for event in history.json()][-2:] == ["IDENTITY_RESOLVED", "CONVERTED"]
