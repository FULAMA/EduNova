import hashlib
from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest

from src.identity.application.use_cases.manage_student_account_invitation import (
    ManageStudentAccountInvitation,
)


class FakeInvitationRepository:
    def __init__(self):
        self.invitation = None
        self.active_account = False
        self.revoked = False
        self.active_enrollment_id = uuid4()

    def find_active_enrollment_id(self, tenant_id, student_id):
        return self.active_enrollment_id

    def issue(self, invitation, now):
        self.invitation = invitation

    def find_current(self, tenant_id, student_id, now):
        return self.invitation

    def revoke_pending(self, tenant_id, student_id, now):
        self.revoked = True
        return True

    def has_active_account(self, tenant_id, student_id):
        return self.active_account

    def linked_login_identifier(self, tenant_id, student_id):
        return "student@example.test" if self.active_account else None


class FakeStudentRepository:
    def __init__(self, student):
        self.student = student

    def get_by_id_and_tenant(self, student_id, tenant_id):
        if self.student and self.student.id == student_id and self.student.tenant_id == tenant_id:
            return self.student
        return None


def build_service(active=True):
    tenant_id, student_id, actor_id = uuid4(), uuid4(), uuid4()
    student = SimpleNamespace(id=student_id, tenant_id=tenant_id, active=active)
    invitations = FakeInvitationRepository()
    service = ManageStudentAccountInvitation(
        invitations, FakeStudentRepository(student)
    )
    return service, invitations, tenant_id, student_id, actor_id


def test_issue_creates_random_token_and_stores_only_sha256_hash():
    service, repository, tenant_id, student_id, actor_id = build_service()

    result = service.issue(tenant_id, student_id, actor_id)

    assert len(result.token) >= 40
    assert result.expires_at > datetime.now(timezone.utc)
    assert repository.invitation.token_hash == hashlib.sha256(
        result.token.encode("utf-8")
    ).hexdigest()
    assert repository.invitation.token_hash != result.token
    assert repository.invitation.status == "PENDING"
    assert repository.invitation.tenant_id == tenant_id
    assert repository.invitation.student_id == student_id


def test_issue_rejects_inactive_student():
    service, _, tenant_id, student_id, actor_id = build_service(active=False)

    with pytest.raises(ValueError, match="inactive"):
        service.issue(tenant_id, student_id, actor_id)


def test_issue_rejects_student_without_active_current_year_enrollment():
    service, repository, tenant_id, student_id, actor_id = build_service()
    repository.active_enrollment_id = None

    with pytest.raises(ValueError, match="inscription active"):
        service.issue(tenant_id, student_id, actor_id)


def test_issue_rejects_student_with_active_account():
    service, repository, tenant_id, student_id, actor_id = build_service()
    repository.active_account = True

    with pytest.raises(ValueError, match="compte actif"):
        service.issue(tenant_id, student_id, actor_id)


def test_revoke_delegates_tenant_scoped_pending_invitation():
    service, repository, tenant_id, student_id, _ = build_service()

    assert service.revoke(tenant_id, student_id) is True
    assert repository.revoked is True


def test_status_reports_existing_active_account():
    service, repository, tenant_id, student_id, _ = build_service()
    repository.active_account = True

    result = service.get_status(tenant_id, student_id)

    assert result.status == "ACTIVE"
    assert result.login_identifier == "student@example.test"
