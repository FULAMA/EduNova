from datetime import date
from uuid import uuid4

from fastapi.testclient import TestClient

from src.academic.domain.entities.enrollment import Enrollment, EnrollmentStatus
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer


def test_production_cors_does_not_allow_loopback_regex_by_default(monkeypatch):
    monkeypatch.setenv("EDUNOVA_ENVIRONMENT", "production")
    monkeypatch.setenv("EDUNOVA_JWT_SECRET", "prod-secret-with-at-least-32-characters-long")
    monkeypatch.setenv("EDUNOVA_CORS_ALLOWED_ORIGINS", "https://app.edunova.example")

    container = ApplicationContainer(database_path=":memory:")
    client = TestClient(create_app(container))

    allowed_resp = client.options(
        "/health",
        headers={
            "Origin": "https://app.edunova.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert allowed_resp.headers.get("access-control-allow-origin") == "https://app.edunova.example"

    blocked_loopback = client.options(
        "/health",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in blocked_loopback.headers


def test_api_json_responses_include_hardened_security_headers():
    container = ApplicationContainer(database_path=":memory:")
    client = TestClient(create_app(container))

    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["x-frame-options"] == "DENY"
    assert resp.headers["referrer-policy"] == "no-referrer"
    assert resp.headers["cache-control"] == "no-store"
    assert resp.headers["content-security-policy"] == "default-src 'none'; frame-ancestors 'none'"


def test_enrollment_transfer_generates_new_uuid():
    enrollment = Enrollment(
        id=uuid4(),
        tenant_id=uuid4(),
        student_id=uuid4(),
        academic_year_id=uuid4(),
        academic_class_id=uuid4(),
        enrollment_date=date(2026, 9, 1),
        status=EnrollmentStatus.ACTIVE,
    )
    target_class = uuid4()
    transferred = enrollment.transfer(
        new_class_id=target_class,
        end_date=date(2026, 10, 1),
        new_establishment="Lycee Pilot",
        reason="Orientation",
    )

    assert transferred.id != enrollment.id
    assert transferred.academic_class_id == target_class
    assert transferred.status == EnrollmentStatus.ACTIVE
    assert transferred.previous_establishment == "Lycee Pilot"
