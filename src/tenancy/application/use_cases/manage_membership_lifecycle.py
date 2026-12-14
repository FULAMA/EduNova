from uuid import UUID

from src.tenancy.application.interfaces.membership_repository import (
    MembershipRepository,
)
from src.tenancy.domain.entities.membership import Membership


class ListTenantMemberships:
    """List memberships scoped to the active tenant (DM-005, DM-006)."""

    def __init__(self, repository: MembershipRepository):
        self._repository = repository

    def execute(self, tenant_id: UUID) -> list[Membership]:
        return self._repository.find_by_tenant(tenant_id)


class AssignMembershipRole:
    """Assign a financial role (ACCOUNTANT/CASHIER) to a tenant membership.

    Tenant scoping and privilege rules are enforced in the domain entity;
    the use case adds the explicit tenant ownership check (DM-005).
    """

    def __init__(self, repository: MembershipRepository):
        self._repository = repository

    def execute(
        self,
        tenant_id: UUID,
        membership_id: UUID,
        new_role: str,
        actor_id: UUID,
        actor_role: str,
        reason: str | None = None,
    ) -> Membership:
        membership = self._repository.find_by_id(membership_id)
        if membership is None or membership.tenant_id != tenant_id:
            raise LookupError("Membership introuvable dans cet etablissement.")
        updated = membership.assign_role(actor_id, actor_role, new_role, reason)
        self._repository.save(updated)
        return updated


class ChangeMembershipStatus:
    """Execute audited tenant membership transitions with self-lockout protection."""

    def __init__(self, repository: MembershipRepository):
        self._repository = repository

    def approve(
        self,
        tenant_id: UUID,
        membership_id: UUID,
        actor_id: UUID,
        actor_role: str,
    ) -> Membership:
        membership = self._get(tenant_id, membership_id)
        updated = membership.approve(actor_id, actor_role)
        self._repository.save(updated)
        return updated

    def suspend(
        self,
        tenant_id: UUID,
        membership_id: UUID,
        actor_id: UUID,
        actor_role: str,
        reason: str,
    ) -> Membership:
        membership = self._get(tenant_id, membership_id)
        if membership.user_id == actor_id:
            raise ValueError("Un administrateur ne peut pas suspendre son propre rattachement.")
        updated = membership.suspend(actor_id, actor_role, reason)
        self._repository.save(updated)
        return updated

    def reactivate(
        self,
        tenant_id: UUID,
        membership_id: UUID,
        actor_id: UUID,
        actor_role: str,
    ) -> Membership:
        membership = self._get(tenant_id, membership_id)
        updated = membership.reactivate(actor_id, actor_role)
        self._repository.save(updated)
        return updated

    def revoke(
        self,
        tenant_id: UUID,
        membership_id: UUID,
        actor_id: UUID,
        actor_role: str,
        reason: str,
    ) -> Membership:
        membership = self._get(tenant_id, membership_id)
        if membership.user_id == actor_id:
            raise ValueError("Un administrateur ne peut pas revoquer son propre rattachement.")
        updated = membership.revoke(actor_id, actor_role, reason)
        self._repository.save(updated)
        return updated

    def _get(self, tenant_id: UUID, membership_id: UUID) -> Membership:
        membership = self._repository.find_by_id(membership_id)
        if membership is None or membership.tenant_id != tenant_id:
            raise LookupError("Membership introuvable dans cet etablissement.")
        return membership
