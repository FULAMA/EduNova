from dataclasses import dataclass
from uuid import UUID

from src.intelligence_platform.application.ports import ConversationStorePort
from src.intelligence_platform.application.data_classification import classify_content
from src.intelligence_platform.domain.contracts import ActorContext, ConversationMessage


@dataclass(frozen=True, slots=True)
class ConversationAccessError(Exception):
    message: str


class ConversationService:
    """Tenant- and actor-scoped conversation lifecycle."""

    def __init__(self, store: ConversationStorePort):
        self._store = store

    def create(self, actor: ActorContext, title: str = "Nouvelle conversation") -> dict:
        normalized = title.strip()
        if not normalized or len(normalized) > 120:
            raise ValueError("Le titre doit contenir entre 1 et 120 caractères.")
        return self._store.create(
            tenant_uid=str(actor.tenant_uid),
            actor_id=str(actor.user_id),
            title=normalized,
            correlation_id=actor.correlation_id,
        )

    def list_for_actor(self, actor: ActorContext, limit: int = 30) -> list[dict]:
        if not 1 <= limit <= 50:
            raise ValueError("La limite doit être comprise entre 1 et 50.")
        return self._store.list_for_actor(
            tenant_uid=str(actor.tenant_uid),
            actor_id=str(actor.user_id),
            limit=limit,
            correlation_id=actor.correlation_id,
        )

    def get(self, actor: ActorContext, conversation_id: UUID) -> dict | None:
        return self._store.get(
            tenant_uid=str(actor.tenant_uid),
            actor_id=str(actor.user_id),
            conversation_id=str(conversation_id),
            correlation_id=actor.correlation_id,
        )

    def add_user_message(
        self,
        actor: ActorContext,
        conversation_id: UUID,
        content: str,
        idempotency_key: str | None = None,
    ) -> dict | None:
        message = ConversationMessage("user", content)
        if idempotency_key is not None:
            key = idempotency_key.strip()
            if not key or len(key) > 128:
                raise ValueError("La clé d'idempotence doit contenir entre 1 et 128 caractères.")
        else:
            key = None
        return self._store.append_user_message(
            tenant_uid=str(actor.tenant_uid),
            actor_id=str(actor.user_id),
            conversation_id=str(conversation_id),
            content=message.content,
            classification=classify_content(message.content).value,
            idempotency_key=key,
            correlation_id=actor.correlation_id,
        )

    def add_assistant_message(
        self, actor: ActorContext, conversation_id: UUID, content: str
    ) -> dict | None:
        message = ConversationMessage("assistant", content)
        return self._store.append_assistant_message(
            tenant_uid=str(actor.tenant_uid),
            actor_id=str(actor.user_id),
            conversation_id=str(conversation_id),
            content=message.content,
            correlation_id=actor.correlation_id,
        )

    def delete(self, actor: ActorContext, conversation_id: UUID) -> bool:
        return self._store.delete(
            tenant_uid=str(actor.tenant_uid),
            actor_id=str(actor.user_id),
            conversation_id=str(conversation_id),
            correlation_id=actor.correlation_id,
        )
