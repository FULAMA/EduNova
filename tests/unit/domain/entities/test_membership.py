from uuid import UUID, uuid4

import pytest

from src.tenancy.domain.entities.membership import (
    Membership,
    MembershipRole,
    MembershipStatus,
)


def test_membership_can_be_created():
    user_id = uuid4()
    tenant_id = uuid4()

    membership = Membership(
        id=uuid4(),
        user_id=user_id,
        tenant_id=tenant_id,
        role="admin",
    )

    assert isinstance(membership.id, UUID)
    assert membership.user_id == user_id
    assert membership.tenant_id == tenant_id
    assert membership.role is MembershipRole.ADMIN
    assert membership.active is True


def test_membership_role_cannot_be_empty():
    with pytest.raises(ValueError, match="role"):
        Membership(
            id=uuid4(),
            user_id=uuid4(),
            tenant_id=uuid4(),
            role="   ",
        )


def test_membership_revocation_is_terminal_and_requires_reason():
    membership = Membership(
        id=uuid4(),
        user_id=uuid4(),
        tenant_id=uuid4(),
        role="DIRECTION",
    )
    actor_id = uuid4()
    suspended = membership.suspend(actor_id, "ADMIN", "access review")
    assert suspended.status is MembershipStatus.SUSPENDED
    assert suspended.active is False

    revoked = suspended.revoke(actor_id, "ADMIN", "membership ended")
    assert revoked.status is MembershipStatus.REVOKED
    with pytest.raises(ValueError, match="Transition interdite"):
        revoked.reactivate(actor_id, "ADMIN")
    with pytest.raises(ValueError, match="motif"):
        membership.suspend(actor_id, "ADMIN", " ")
