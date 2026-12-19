import json
from unittest.mock import MagicMock, patch

import pytest

from src.infrastructure.ai.openai_compatible_client import (
    OpenAICompatibleChatClient,
    PROVIDERS,
)


def _response(status=200, content=None):
    response = MagicMock()
    response.status = status
    response.read.return_value = json.dumps({
        "choices": [{"message": {"content": json.dumps(content or {"answer": "ok"})}}]
    }).encode()
    return response


def test_groq_request_uses_allowlisted_host_and_configured_model():
    connection = MagicMock()
    connection.getresponse.return_value = _response(content={"answer": "ready"})
    with patch(
        "src.infrastructure.ai.openai_compatible_client.http.client.HTTPSConnection",
        return_value=connection,
    ) as https, patch.dict("os.environ", {"EDUNOVA_GROQ_MODEL": "test-model"}):
        result = OpenAICompatibleChatClient().generate_json(
            "Analyse sans données personnelles", "groq", api_key="test-secret"
        )

    assert result == {"answer": "ready"}
    https.assert_called_once_with("api.groq.com", timeout=12.0)
    args, kwargs = connection.request.call_args
    assert args[:2] == ("POST", "/openai/v1/chat/completions")
    assert kwargs["headers"]["Authorization"] == "Bearer test-secret"
    assert json.loads(kwargs["body"])["model"] == "test-model"
    connection.close.assert_called_once()


@pytest.mark.parametrize("provider", ["groq", "openrouter", "qwen", "mistral"])
def test_provider_endpoints_are_https_and_allowlisted(provider):
    config = PROVIDERS[provider]
    assert config.host in {
        "api.groq.com", "openrouter.ai",
        "dashscope-intl.aliyuncs.com", "api.mistral.ai",
    }
    assert config.path.startswith("/")


def test_unknown_provider_is_disabled_without_network_call():
    with patch(
        "src.infrastructure.ai.openai_compatible_client.http.client.HTTPSConnection"
    ) as https:
        assert OpenAICompatibleChatClient().generate_json("test", "custom") is None
    https.assert_not_called()


def test_missing_api_key_returns_none_without_network_call():
    with patch.dict("os.environ", {"GROQ_API_KEY": ""}, clear=True), patch(
        "src.infrastructure.ai.openai_compatible_client.http.client.HTTPSConnection"
    ) as https:
        assert OpenAICompatibleChatClient().generate_json("test", "groq") is None
    https.assert_not_called()


def test_invalid_json_response_is_rejected_and_connection_closed():
    connection = MagicMock()
    response = MagicMock()
    response.status = 200
    response.read.return_value = b'{"choices":[{"message":{"content":"not-json"}}]}'
    connection.getresponse.return_value = response
    with patch(
        "src.infrastructure.ai.openai_compatible_client.http.client.HTTPSConnection",
        return_value=connection,
    ):
        assert OpenAICompatibleChatClient().generate_json(
            "test", "groq", api_key="test-secret"
        ) is None
    connection.close.assert_called_once()


def test_auto_provider_order_is_stable_and_only_configured_providers_are_used():
    with patch.dict("os.environ", {
        "GROQ_API_KEY": "g",
        "OPENROUTER_API_KEY": "",
        "DASHSCOPE_API_KEY": "q",
        "MISTRAL_API_KEY": "",
    }, clear=True):
        assert OpenAICompatibleChatClient.configured_providers() == ("groq", "qwen")


def test_student_records_are_not_sent_to_external_ai_without_explicit_opt_in():
    from src.infrastructure.ai.pedagogical_ai_service import EduNovaAIPedagogicalService

    with patch.dict("os.environ", {
        "EDUNOVA_AI_PROVIDER": "groq",
        "GROQ_API_KEY": "configured-secret",
        "EDUNOVA_AI_ALLOW_STUDENT_DATA": "false",
    }, clear=True):
        service = EduNovaAIPedagogicalService()
        assert service._has_ai_credentials() is False


def test_external_ai_requires_both_opt_in_and_provider_credentials():
    from src.infrastructure.ai.pedagogical_ai_service import EduNovaAIPedagogicalService

    with patch.dict("os.environ", {
        "EDUNOVA_AI_PROVIDER": "groq",
        "GROQ_API_KEY": "configured-secret",
        "EDUNOVA_AI_ALLOW_STUDENT_DATA": "true",
    }, clear=True):
        service = EduNovaAIPedagogicalService()
        assert service._has_ai_credentials() is True
