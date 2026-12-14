"""
Tests d'intégration HTTP — Communications institutionnelles (DM-045, RB-PORT-001).

Scénarios vérifiés :
1. ADMIN crée une annonce brouillon (POST /announcements -> 201)
2. Cycle de vie : publication d'un brouillon (POST /announcements/{id}/publish -> 200)
3. Interdiction de publier une annonce déjà publiée (400)
4. Archivage d'une annonce publiée (POST /announcements/{id}/archive -> 200)
5. Interdiction d'archiver un brouillon (400)
6. RBAC : un PARENT ne peut pas créer d'annonce (403)
7. Filtrage par audience : le parent voit PARENTS + ALL, pas TEACHERS
8. Un enseignant ne voit pas les annonces PARENTS
9. Isolation tenant : une annonce d'un autre établissement n'est pas visible
10. ADMIN/DIRECTION voient toutes les annonces (GET /announcements)
"""

from uuid import uuid4

from fastapi.testclient import TestClient

from src.identity.domain.entities.user import User
from src.infrastructure.security.jwt_service import JwtService
from src.presentation.api.app import create_app
from src.presentation.api.container import ApplicationContainer
from tests.support.security import TEST_JWT_SECRET
from tests.support.tenant import TEST_TENANT_ID, seed_membership


def _make_client(
    role: str = "ADMIN",
    tenant_id=TEST_TENANT_ID,
    container=None,
    *,
    membership_role: str | None = None,
):
    container = container or ApplicationContainer(database_path=":memory:")
    user = User(uuid4(), f"{role.lower()}-{uuid4().hex[:6]}@edunova.test", "hashed-pass", role)
    container._user_repository().save(user)
    seed_membership(
        container,
        user.id,
        tenant_id=tenant_id,
        role=membership_role or role,
    )

    token = JwtService(secret_key=TEST_JWT_SECRET).create_access_token(
        user_id=user.id, role=role, tenant_id=tenant_id,
    )
    client = TestClient(create_app(container))
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client, container, user


def test_admin_creates_draft_announcement():
    client, _, _ = _make_client(role="ADMIN")
    resp = client.post("/announcements", json={
        "title": "Reunion des parents",
        "body": "La reunion des parents se tiendra samedi a 9h.",
        "audience": "PARENTS",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "DRAFT"
    assert data["audience"] == "PARENTS"
    assert data["published_at"] is None


def test_publish_draft_then_archive_lifecycle():
    client, _, _ = _make_client(role="DIRECTION")
    created = client.post("/announcements", json={
        "title": "Examen national",
        "body": "Les examens commencent le 15 du mois.",
        "audience": "ALL",
    }).json()

    published = client.post(f"/announcements/{created['id']}/publish")
    assert published.status_code == 200
    assert published.json()["status"] == "PUBLISHED"
    assert published.json()["published_at"] is not None

    # Republier un Already publie -> 400
    republish = client.post(f"/announcements/{created['id']}/publish")
    assert republish.status_code == 400

    archived = client.post(f"/announcements/{created['id']}/archive")
    assert archived.status_code == 200
    assert archived.json()["status"] == "ARCHIVED"
    assert archived.json()["archived_at"] is not None


def test_cannot_archive_draft():
    client, _, _ = _make_client(role="ADMIN")
    created = client.post("/announcements", json={
        "title": "Brouillon", "body": "Pas encore publie.", "audience": "ALL",
    }).json()
    resp = client.post(f"/announcements/{created['id']}/archive")
    assert resp.status_code == 400


def test_parent_cannot_create_announcement():
    client, _, _ = _make_client(role="PARENT")
    resp = client.post("/announcements", json={
        "title": "Test", "body": "Corps", "audience": "ALL",
    })
    assert resp.status_code == 403


def test_audience_filtering_for_parent():
    admin_client, container, _ = _make_client(role="ADMIN")
    admin_client.post("/announcements", json={
        "title": "Infos parents", "body": "Specifique parents.", "audience": "PARENTS"})
    admin_client.post("/announcements", json={
        "title": "Infos enseignants", "body": "Specifique enseignants.", "audience": "TEACHERS"})
    admin_client.post("/announcements", json={
        "title": "General", "body": "Tout le monde.", "audience": "ALL"})
    for announcement in admin_client.get("/announcements").json():
        admin_client.post(f"/announcements/{announcement['id']}/publish")

    parent_client, _, _ = _make_client(role="PARENT", container=container)
    visible = {a["title"] for a in parent_client.get("/announcements/published").json()}
    assert visible == {"Infos parents", "General"}


def test_teacher_does_not_see_parents_audience():
    admin_client, container, _ = _make_client(role="ADMIN")
    admin_client.post("/announcements", json={
        "title": "Infos parents", "body": "Specifique parents.", "audience": "PARENTS"})
    admin_client.post("/announcements", json={
        "title": "Conseil pedagogique", "body": "Specifique enseignants.", "audience": "TEACHERS"})
    for announcement in admin_client.get("/announcements").json():
        admin_client.post(f"/announcements/{announcement['id']}/publish")

    teacher_client, _, _ = _make_client(role="TEACHER", container=container)
    visible = {a["title"] for a in teacher_client.get("/announcements/published").json()}
    assert visible == {"Conseil pedagogique"}


def test_published_audience_uses_active_membership_role_not_global_role():
    admin_client, container, _ = _make_client(role="ADMIN")
    for title, audience in (
        ("Infos parents", "PARENTS"),
        ("Infos enseignants", "TEACHERS"),
        ("General", "ALL"),
    ):
        admin_client.post(
            "/announcements",
            json={"title": title, "body": "Information.", "audience": audience},
        )
    for announcement in admin_client.get("/announcements").json():
        admin_client.post(f"/announcements/{announcement['id']}/publish")

    global_admin_parent = _make_client(
        role="ADMIN", container=container, membership_role="PARENT"
    )[0]
    parent_titles = {
        item["title"]
        for item in global_admin_parent.get("/announcements/published").json()
    }
    assert parent_titles == {"Infos parents", "General"}

    global_parent_prof = _make_client(
        role="PARENT", container=container, membership_role="PROF"
    )[0]
    prof_titles = {
        item["title"]
        for item in global_parent_prof.get("/announcements/published").json()
    }
    assert prof_titles == {"Infos enseignants", "General"}


def test_tenant_isolation_on_published_list():
    client, _, _ = _make_client(role="ADMIN")
    other_tenant = uuid4()
    other_client, other_container, _ = _make_client(role="ADMIN", tenant_id=other_tenant)
    other_client.post("/announcements", json={
        "title": "Annonce autre ecole", "body": "Invisible ici.", "audience": "ALL"})

    # Publier dans l'autre etablissement
    created = other_client.get("/announcements").json()[0]
    other_client.post(f"/announcements/{created['id']}/publish")

    visible = {a["title"] for a in client.get("/announcements/published").json()}
    assert "Annonce autre ecole" not in visible


def test_admin_sees_all_statuses_in_management_list():
    client, _, _ = _make_client(role="ADMIN")
    client.post("/announcements", json={
        "title": "Brouillon", "body": "Corps.", "audience": "ALL"})
    created = client.post("/announcements", json={
        "title": "Publie", "body": "Corps.", "audience": "ALL"}).json()
    client.post(f"/announcements/{created['id']}/publish")

    data = client.get("/announcements").json()
    statuses = {a["title"]: a["status"] for a in data}
    assert statuses["Brouillon"] == "DRAFT"
    assert statuses["Publie"] == "PUBLISHED"
