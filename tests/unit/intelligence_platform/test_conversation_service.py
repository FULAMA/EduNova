from uuid import UUID, uuid4

import pytest

from src.intelligence_platform.application.conversation_service import ConversationService
from src.intelligence_platform.domain.contracts import ActorContext


class MemoryStore:
    def __init__(self):
        self.rows = {}

    def create(self, *, tenant_uid, actor_id, title, correlation_id):
        item = {"id": str(uuid4()), "tenant_uid": tenant_uid, "actor_id": actor_id, "title": title, "messages": []}
        self.rows[item["id"]] = item
        return item

    def list_for_actor(self, *, tenant_uid, actor_id, limit, correlation_id):
        return [item for item in self.rows.values() if item["tenant_uid"] == tenant_uid and item["actor_id"] == actor_id][:limit]

    def get(self, *, tenant_uid, actor_id, conversation_id, correlation_id):
        item = self.rows.get(conversation_id)
        if item is None or item["tenant_uid"] != tenant_uid or item["actor_id"] != actor_id:
            return None
        return item

    def append_user_message(self, *, tenant_uid, actor_id, conversation_id, content, idempotency_key, correlation_id):
        item = self.get(tenant_uid=tenant_uid, actor_id=actor_id, conversation_id=conversation_id, correlation_id=correlation_id)
        if item is None:
            return None
        message = {"id": str(uuid4()), "role": "user", "content": content, "idempotency_key": idempotency_key}
        item["messages"].append(message)
        return message

    def delete(self, *, tenant_uid, actor_id, conversation_id, correlation_id):
        item = self.get(tenant_uid=tenant_uid, actor_id=actor_id, conversation_id=conversation_id, correlation_id=correlation_id)
        if item is None:
            return False
        del self.rows[conversation_id]
        return True


def actor(tenant=None, user=None):
    return ActorContext(user or uuid4(), tenant or uuid4(), "DIRECTION", frozenset({"intelligence.conversation.use"}), "trace")


def test_conversation_is_scoped_to_tenant_and_actor():
    store = MemoryStore()
    service = ConversationService(store)
    owner = actor()
    created = service.create(owner)
    assert service.get(owner, uuid4()) is None
    assert service.get(actor(tenant=owner.tenant_uid), UUID(created["id"])) is None
    assert service.get(actor(user=owner.user_id), UUID(created["id"])) is None


def test_create_rejects_blank_or_oversized_title():
    service = ConversationService(MemoryStore())
    with pytest.raises(ValueError):
        service.create(actor(), "   ")
    with pytest.raises(ValueError):
        service.create(actor(), "x" * 121)


def test_message_is_user_only_and_content_is_bounded():
    service = ConversationService(MemoryStore())
    owner = actor()
    created = service.create(owner)
    with pytest.raises(ValueError):
        service.add_user_message(owner, UUID(created["id"]), " ")
    with pytest.raises(ValueError):
        service.add_user_message(owner, UUID(created["id"]), "x" * 20001)


def test_list_limit_is_bounded():
    service = ConversationService(MemoryStore())
    with pytest.raises(ValueError):
        service.list_for_actor(actor(), 51)
