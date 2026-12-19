from __future__ import annotations

import re

from src.intelligence_platform.application.data_classification import classify_content
from src.intelligence_platform.domain.contracts import ActorContext, DataClassification


_MEMORY_KEY = re.compile(r"^[a-z0-9][a-z0-9._-]{2,79}$")


class ActorMemoryService:
    """Explicit user-controlled memory; never auto-extracts or auto-shares."""

    MAX_CONTENT_LENGTH = 1000
    TTL_DAYS = 90

    def __init__(self, store):
        self._store = store

    def save(self, actor: ActorContext, memory_key: str, content: str) -> dict[str, object]:
        key = memory_key.strip().casefold()
        value = content.strip()
        if not _MEMORY_KEY.fullmatch(key):
            raise ValueError("La clé mémoire doit contenir 3 à 80 caractères alphanumériques, points, tirets ou underscores.")
        if not value or len(value) > self.MAX_CONTENT_LENGTH:
            raise ValueError("Le contenu mémoire doit contenir entre 1 et 1000 caractères.")
        if classify_content(value) == DataClassification.RESTRICTED:
            raise ValueError("Les informations restreintes (secrets, données médicales ou identifiants sensibles) ne peuvent pas être mémorisées.")
        return self._store.save(
            tenant_uid=str(actor.tenant_uid),
            actor_id=str(actor.user_id),
            memory_key=key,
            content=value,
            correlation_id=actor.correlation_id,
            ttl_days=self.TTL_DAYS,
        )

    def list(self, actor: ActorContext) -> list[dict[str, object]]:
        return self._store.list_for_actor(
            tenant_uid=str(actor.tenant_uid),
            actor_id=str(actor.user_id),
            correlation_id=actor.correlation_id,
        )

    def delete(self, actor: ActorContext, memory_id: str) -> bool:
        return self._store.delete(
            tenant_uid=str(actor.tenant_uid),
            actor_id=str(actor.user_id),
            memory_id=memory_id,
            correlation_id=actor.correlation_id,
        )
