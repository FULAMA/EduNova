"""
Tests d'intégration HTTP — Contestation de note et cycle de réclamation (Décision 18).

Scénarios vérifiés :
1. Soumission d'une contestation valide (POST /academic/disputes -> 201 SUBMITTED)
2. Rejet si motif manquant ou trop court (422)
3. Rejet si entité référencée introuvable (404)
4. Mise sous examen par la direction (POST /academic/disputes/{id}/review -> UNDER_REVIEW)
5. Résolution avec acceptation motivée (POST /academic/disputes/{id}/resolve -> ACCEPTED)
6. Résolution avec rejet motivé (POST /academic/disputes/{id}/resolve -> REJECTED)
7. Double résolution interdite (400)
8. Règle impérative Décision 18 : la contestation ne modifie jamais automatiquement la note
9. RBAC : un élève ne peut ni mettre sous examen ni résoudre une contestation (403)
10. Isolation multi-tenant stricte (404)
"""

from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from src.academic.domain.entities.academic_class import AcademicClass
from src.academic.domain.entities.student_assignment import StudentAssignment, StudentAssignmentStatus
from src.academic.domain.entities.teacher_assignment import TeacherAssignment
from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership


def _make_academic_client(role: str = "ADMIN", tenant_id=TEST_TENANT_ID):
    container = ApplicationContainer(database_path=":memory:")
    user = User(uuid4(), f"{role.lower()}-{uuid4().hex[:6]}@edunova.test", "hashed-pass", role)
    container._user_repository().save(user)
    seed_membership(container, user.id, tenant_id=tenant_id, role=role)

    student_id = uuid4()
    year_id = uuid4()
    period_id = uuid4()
    subject_id = uuid4()

    with container._database.connect() as conn:
        conn.execute(
            "INSERT INTO students (id, tenant_id, first_name, last_name, active) VALUES (?, ?, 'Alice', 'Mbuyi', 1)",
            (str(student_id), str(tenant_id)),
        )
        conn.execute(
            """INSERT INTO academic_years (id, tenant_id, label, start_date, end_date, status)
               VALUES (?, ?, '2026-2027', '2026-09-01', '2027-06-30', 'ACTIVE')""",
            (str(year_id), str(tenant_id)),
        )
        conn.execute(
            """INSERT INTO academic_periods (id, tenant_id, academic_year_id, name, start_date, end_date)
               VALUES (?, ?, ?, 'Trimestre 1', '2026-09-01', '2026-12-15')""",
            (str(period_id), str(tenant_id), str(year_id)),
        )
        conn.execute(
            """INSERT INTO subjects (id, tenant_id, name, code, coefficient, active)
               VALUES (?, ?, 'Mathematiques', 'MATH101', 3.0, 1)""",
            (str(subject_id), str(tenant_id)),
        )
        if role == "STUDENT":
            conn.execute(
                """INSERT INTO student_user_links (tenant_id, user_id, student_id, created_by, created_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    str(tenant_id),
                    str(user.id),
                    str(student_id),
                    str(user.id),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )

    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id, role=role, tenant_id=tenant_id,
    )
    client = TestClient(create_app(container))
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client, container, student_id, period_id, subject_id


def test_submit_grade_dispute_nominal():
    client, _, student_id, period_id, subject_id = _make_academic_client(role="STUDENT")

    resp = client.post(
        "/academic/disputes",
        json={
            "student_id": str(student_id),
            "academic_period_id": str(period_id),
            "subject_id": str(subject_id),
            "reason": "Erreur d'addition sur la copie d'examen du premier trimestre.",
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["student_id"] == str(student_id)
    assert data["academic_period_id"] == str(period_id)
    assert data["subject_id"] == str(subject_id)
    assert data["status"] == "SUBMITTED"
    assert "submitted_at" in data
    assert data["reviewed_by"] is None


def test_submit_grade_dispute_rejects_missing_reason():
    client, _, student_id, period_id, subject_id = _make_academic_client(role="STUDENT")

    resp = client.post(
        "/academic/disputes",
        json={
            "student_id": str(student_id),
            "academic_period_id": str(period_id),
            "subject_id": str(subject_id),
            "reason": "   ",
        },
    )
    assert resp.status_code == 422


def test_submit_grade_dispute_rejects_unknown_subject():
    client, _, student_id, period_id, _ = _make_academic_client(role="STUDENT")

    resp = client.post(
        "/academic/disputes",
        json={
            "student_id": str(student_id),
            "academic_period_id": str(period_id),
            "subject_id": str(uuid4()),
            "reason": "Contestation sur matiere inexistante.",
        },
    )
    assert resp.status_code == 404
    assert "Matiere introuvable" in resp.json()["detail"]


def test_grade_dispute_workflow_review_and_accepted():
    client_admin, _, student_id, period_id, subject_id = _make_academic_client(role="DIRECTION")

    # 1. Soumission
    submit_resp = client_admin.post(
        "/academic/disputes",
        json={
            "student_id": str(student_id),
            "academic_period_id": str(period_id),
            "subject_id": str(subject_id),
            "reason": "Copie physique portant la mention 16/20 saisie comme 06/20.",
        },
    )
    assert submit_resp.status_code == 201
    dispute_id = submit_resp.json()["id"]

    # 2. Passage sous examen
    review_resp = client_admin.post(f"/academic/disputes/{dispute_id}/review")
    assert review_resp.status_code == 200, review_resp.text
    review_data = review_resp.json()
    assert review_data["status"] == "UNDER_REVIEW"
    assert review_data["reviewed_by"] is not None
    assert review_data["reviewed_at"] is not None

    # 3. Résolution ACCEPTED
    resolve_resp = client_admin.post(
        f"/academic/disputes/{dispute_id}/resolve",
        json={
            "decision": "ACCEPTED",
            "resolution_notes": "Apres verification de la souche papier, la note est bien 16/20. Correction autorisee.",
        },
    )
    assert resolve_resp.status_code == 200, resolve_resp.text
    resolve_data = resolve_resp.json()
    assert resolve_data["status"] == "ACCEPTED"
    assert resolve_data["resolution_notes"] is not None
    assert resolve_data["resolved_at"] is not None


def test_grade_dispute_cannot_be_resolved_twice():
    client, _, student_id, period_id, subject_id = _make_academic_client(role="ADMIN")

    sub = client.post(
        "/academic/disputes",
        json={
            "student_id": str(student_id),
            "academic_period_id": str(period_id),
            "subject_id": str(subject_id),
            "reason": "Reclamation sur la seconde interrogation.",
        },
    ).json()
    did = sub["id"]

    res1 = client.post(
        f"/academic/disputes/{did}/resolve",
        json={"decision": "REJECTED", "resolution_notes": "Bareme applique sans erreur de calcul."},
    )
    assert res1.status_code == 200
    assert res1.json()["status"] == "REJECTED"

    # Tentative de re-résolution -> 400
    res2 = client.post(
        f"/academic/disputes/{did}/resolve",
        json={"decision": "ACCEPTED", "resolution_notes": "Changement d avis."},
    )
    assert res2.status_code == 400
    assert "deja ete resolue" in res2.json()["detail"]


def test_grade_dispute_rbac_student_cannot_review_or_resolve():
    client_student, _, student_id, period_id, subject_id = _make_academic_client(role="STUDENT")

    sub = client_student.post(
        "/academic/disputes",
        json={
            "student_id": str(student_id),
            "academic_period_id": str(period_id),
            "subject_id": str(subject_id),
            "reason": "Reclamation etudiant ordinaire.",
        },
    ).json()
    did = sub["id"]

    # Student ne peut ni review ni resolve -> 403 Forbidden
    assert client_student.post(f"/academic/disputes/{did}/review").status_code == 403
    assert client_student.post(
        f"/academic/disputes/{did}/resolve",
        json={"decision": "ACCEPTED", "resolution_notes": "Auto-validation interdite."},
    ).status_code == 403


def test_grade_dispute_cross_tenant_isolation():
    client_a, container, student_id, period_id, subject_id = _make_academic_client(role="ADMIN", tenant_id=TEST_TENANT_ID)

    sub = client_a.post(
        "/academic/disputes",
        json={
            "student_id": str(student_id),
            "academic_period_id": str(period_id),
            "subject_id": str(subject_id),
            "reason": "Reclamation etablissement A.",
        },
    ).json()
    did = sub["id"]

    # Client sur tenant B
    other_tenant = uuid4()
    user_b = User(uuid4(), f"admin-{uuid4().hex[:6]}@other.test", "pwd", "ADMIN")
    container._user_repository().save(user_b)
    seed_membership(container, user_b.id, tenant_id=other_tenant, role="ADMIN")
    token_b = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user_b.id, role="ADMIN", tenant_id=other_tenant,
    )
    client_b = TestClient(create_app(container))
    client_b.headers.update({"Authorization": f"Bearer {token_b}"})

    # L'admin du tenant B ne peut ni examiner ni résoudre la contestation du tenant A -> 404
    assert client_b.post(f"/academic/disputes/{did}/review").status_code == 404
    assert client_b.post(
        f"/academic/disputes/{did}/resolve",
        json={"decision": "REJECTED", "resolution_notes": "Autre tenant."},
    ).status_code == 404


def test_grade_dispute_acceptance_does_not_silently_modify_grades():
    client_admin, container, student_id, period_id, subject_id = _make_academic_client(role="DIRECTION")

    # Créer un dossier académique existant avec une note initiale
    with container._database.connect() as conn:
        conn.execute(
            """INSERT INTO student_academic_records
               (tenant_id, student_id, academic_period_id, general_average, failed_subjects, credits_obtained, total_credits, version, status)
               VALUES (?, ?, ?, 10.0, 0, 0.0, 0.0, 1, 'VALIDATED')""",
            (str(TEST_TENANT_ID), str(student_id), str(period_id)),
        )

    # 1. Soumission d'une contestation
    sub = client_admin.post(
        "/academic/disputes",
        json={
            "student_id": str(student_id),
            "academic_period_id": str(period_id),
            "subject_id": str(subject_id),
            "reason": "Note contestee de 10.0.",
        },
    ).json()
    did = sub["id"]

    # 2. Résolution ACCEPTED
    res = client_admin.post(
        f"/academic/disputes/{did}/resolve",
        json={
            "decision": "ACCEPTED",
            "resolution_notes": "Reclamation legitime. Doit faire l objet d une correction manuelle tracee.",
        },
    )
    assert res.status_code == 200
    assert res.json()["status"] == "ACCEPTED"

    # 3. Vérification impérative Décision 18 : la note n'a pas été modifiée silencieusement
    with container._database.connect() as conn:
        rec = conn.execute(
            "SELECT general_average, version FROM student_academic_records WHERE student_id = ? AND academic_period_id = ?",
            (str(student_id), str(period_id)),
        ).fetchone()
        assert rec["general_average"] == 10.0
        assert rec["version"] == 1


def test_grade_disputes_enforce_rbac_and_prevent_idor():
    client_admin, container, student_id, period_id, subject_id = _make_academic_client(role="ADMIN")
    other_student_id = uuid4()
    with container._database.connect() as conn:
        conn.execute(
            "INSERT INTO students (id, tenant_id, first_name, last_name, active) VALUES (?, ?, 'Bob', 'Kabila', 1)",
            (str(other_student_id), str(TEST_TENANT_ID)),
        )

    # Admin soumet une contestation pour Bob
    resp_admin = client_admin.post(
        "/academic/disputes",
        json={
            "student_id": str(other_student_id),
            "academic_period_id": str(period_id),
            "subject_id": str(subject_id),
            "reason": "Verification note de Bob.",
        },
    )
    assert resp_admin.status_code == 201

    # Un élève lié à Alice ne peut ni soumettre ni lister les contestations de Bob (IDOR -> 403)
    student_user = User(uuid4(), f"alice-{uuid4().hex[:6]}@edunova.test", "hashed-pass", "STUDENT")
    container._user_repository().save(student_user)
    seed_membership(container, student_user.id, tenant_id=TEST_TENANT_ID, role="STUDENT")
    with container._database.connect() as conn:
        conn.execute(
            """INSERT INTO student_user_links (tenant_id, user_id, student_id, created_by, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (
                str(TEST_TENANT_ID),
                str(student_user.id),
                str(student_id),
                str(student_user.id),
                datetime.now(timezone.utc).isoformat(),
            ),
        )
    student_token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=student_user.id, role="STUDENT", tenant_id=TEST_TENANT_ID,
    )
    client_student = TestClient(create_app(container))
    client_student.headers.update({"Authorization": f"Bearer {student_token}"})

    assert client_student.post(
        "/academic/disputes",
        json={
            "student_id": str(other_student_id),
            "academic_period_id": str(period_id),
            "subject_id": str(subject_id),
            "reason": "Tentative IDOR sur un autre eleve.",
        },
    ).status_code == 403
    assert client_student.get(f"/academic/disputes?student_id={other_student_id}").status_code == 403
    assert client_student.get("/academic/disputes").json() == []

    # Un caissier ne peut ni soumettre ni lire les contestations (RBAC -> 403)
    cashier_user = User(uuid4(), f"cashier-{uuid4().hex[:6]}@edunova.test", "hashed-pass", "CASHIER")
    container._user_repository().save(cashier_user)
    seed_membership(container, cashier_user.id, tenant_id=TEST_TENANT_ID, role="CASHIER")
    cashier_token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=cashier_user.id, role="CASHIER", tenant_id=TEST_TENANT_ID,
    )
    client_cashier = TestClient(create_app(container))
    client_cashier.headers.update({"Authorization": f"Bearer {cashier_token}"})
    assert client_cashier.get("/academic/disputes").status_code == 403
    assert client_cashier.post(
        "/academic/disputes",
        json={
            "student_id": str(student_id),
            "academic_period_id": str(period_id),
            "subject_id": str(subject_id),
            "reason": "Role caissier non autorise.",
        },
    ).status_code == 403



def test_teacher_grade_disputes_are_limited_to_active_student_subject_period_assignment():
    client, container, student_id, period_id, subject_id = _make_academic_client(role="TEACHER")
    token = client.headers["Authorization"].split(" ", 1)[1]
    teacher_id = UUID(JwtService(secret_key=TEST_JWT_SECRET).decode_token(token)["sub"])
    period = container._academic_period_repository().find_by_id(period_id, TEST_TENANT_ID)
    assert period is not None and period.academic_year_id is not None
    year_id = period.academic_year_id
    with container._database.connect() as conn:
        conn.execute("UPDATE academic_periods SET status = 'ACTIVE' WHERE id = ?", (str(period_id),))

    admin_id = uuid4()
    admin = User(admin_id, f"admin-{uuid4().hex[:6]}@edunova.test", "hashed-pass", "ADMIN")
    container._user_repository().save(admin)
    class_id = uuid4()
    container._academic_class_repository().save(
        AcademicClass(class_id, TEST_TENANT_ID, "6eme scientifique")
    )

    now = datetime.now(timezone.utc)
    container._student_assignment_repository().save_active(
        StudentAssignment(
            uuid4(), TEST_TENANT_ID, student_id, year_id, class_id, None,
            StudentAssignmentStatus.ACTIVE, admin_id, now, now,
        )
    )
    container._teacher_assignment_repository().save(
        TeacherAssignment(
            TEST_TENANT_ID, teacher_id, class_id, subject_id, year_id, admin_id, now,
        )
    )

    allowed = client.post(
        "/academic/disputes",
        json={
            "student_id": str(student_id),
            "academic_period_id": str(period_id),
            "subject_id": str(subject_id),
            "reason": "Verification de la note de mathematiques.",
        },
    )
    assert allowed.status_code == 201, allowed.text

    other_student_id = uuid4()
    with container._database.connect() as conn:
        conn.execute(
            "INSERT INTO students (id, tenant_id, first_name, last_name, active) VALUES (?, ?, 'Bob', 'Kabila', 1)",
            (str(other_student_id), str(TEST_TENANT_ID)),
        )

    denied_student = client.post(
        "/academic/disputes",
        json={
            "student_id": str(other_student_id),
            "academic_period_id": str(period_id),
            "subject_id": str(subject_id),
            "reason": "Tentative hors affectation.",
        },
    )
    assert denied_student.status_code == 403

    denied_subject = client.post(
        "/academic/disputes",
        json={
            "student_id": str(student_id),
            "academic_period_id": str(period_id),
            "subject_id": str(uuid4()),
            "reason": "Tentative sur une autre matiere.",
        },
    )
    assert denied_subject.status_code == 403

    assert client.get("/academic/disputes").status_code == 400
    listed = client.get(
        f"/academic/disputes?student_id={student_id}&subject_id={subject_id}&academic_period_id={period_id}"
    )
    assert listed.status_code == 200, listed.text
    assert len(listed.json()) == 1
    assert listed.json()[0]["student_id"] == str(student_id)
