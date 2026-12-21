from uuid import uuid4

from src.shared.application.context.tenant_context import TenantContext
from src.tenancy.domain.entities.tenant import Tenant


def test_tenant_uid_is_an_alias_of_the_immutable_canonical_tenant_id():
    tenant_id = uuid4()
    tenant = Tenant(id=tenant_id, name="Ecole pilote", slug="ecole-pilote")

    assert tenant.tenant_uid == tenant.id == tenant_id
    assert TenantContext(tenant_id).tenant_uid == tenant_id
    assert TenantContext(tenant_id).tenant_id == tenant_id
