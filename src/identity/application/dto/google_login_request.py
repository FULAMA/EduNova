from uuid import UUID

from dataclasses import dataclass


@dataclass(frozen=True)
class GoogleLoginRequest:
    id_token: str
    nonce: str
    tenant_id: UUID | None = None
    tenant_identifier: str | None = None
