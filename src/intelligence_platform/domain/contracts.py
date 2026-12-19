from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID


class DataClassification(StrEnum):
    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    RESTRICTED = "restricted"


@dataclass(frozen=True, slots=True)
class ActorContext:
    user_id: UUID
    tenant_uid: UUID
    role: str
    permissions: frozenset[str]
    correlation_id: str


@dataclass(frozen=True, slots=True)
class ConversationMessage:
    role: str
    content: str

    def __post_init__(self) -> None:
        if self.role not in {"system", "user", "assistant"}:
            raise ValueError("Rôle de message non autorisé.")
        if not self.content.strip() or len(self.content) > 20000:
            raise ValueError("Contenu de message vide ou trop volumineux.")


@dataclass(frozen=True, slots=True)
class ToolDefinition:
    name: str
    required_permission: str
    mutating: bool = False
    confirmation_required: bool = False
    minimum_classification: DataClassification = DataClassification.INTERNAL


@dataclass(frozen=True, slots=True)
class ToolInvocation:
    name: str
    tenant_uid: UUID
    arguments: dict[str, object]
    confirmation_id: str | None = None
