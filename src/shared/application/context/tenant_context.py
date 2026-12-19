from uuid import UUID


class TenantContext:
    def __init__(self, tenant_id: UUID | None):
        if tenant_id is None:
            raise ValueError("Le tenant actif est obligatoire.")

        self.tenant_id = tenant_id

    @property
    def tenant_uid(self) -> UUID:
        """Compatibility name for the canonical tenant UUID; never a second identity."""
        return self.tenant_id
