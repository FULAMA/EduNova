import pytest

from src.intelligence_platform.application.model_gateway import ModelGateway, ModelConsentRequired, ModelGatewayError
from src.intelligence_platform.domain.contracts import ConversationMessage, DataClassification


class FakeProvider:
    def __init__(self, result):
        self.result = result
        self.calls = 0

    def generate_json(self, prompt, provider=None):
        self.calls += 1
        return self.result


def test_confidential_conversation_never_leaves_without_tenant_consent():
    provider = FakeProvider({"answer": "Réponse"})
    gateway = ModelGateway(provider)
    with pytest.raises(ModelConsentRequired):
        gateway.complete(
            (ConversationMessage("user", "Bonjour"),),
            classification=DataClassification.CONFIDENTIAL,
        )
    assert provider.calls == 0


def test_restricted_data_is_blocked_even_with_consent():
    provider = FakeProvider({"answer": "Réponse"})
    with pytest.raises(ModelConsentRequired):
        ModelGateway(provider).complete(
            (ConversationMessage("user", "Dossier médical"),),
            classification=DataClassification.RESTRICTED,
            tenant_external_ai_consent=True,
        )
    assert provider.calls == 0


def test_confidential_data_can_be_sent_only_after_explicit_tenant_consent():
    provider = FakeProvider({"answer": " Synthèse disponible. "})
    result = ModelGateway(provider).complete(
        (ConversationMessage("user", "Résume les indicateurs agrégés"),),
        classification=DataClassification.CONFIDENTIAL,
        tenant_external_ai_consent=True,
    )
    assert result.answer == "Synthèse disponible."
    assert provider.calls == 1


def test_invalid_provider_output_fails_closed():
    with pytest.raises(ModelGatewayError):
        ModelGateway(FakeProvider({"wrong": "shape"})).complete(
            (ConversationMessage("user", "Bonjour"),),
            classification=DataClassification.INTERNAL,
        )
