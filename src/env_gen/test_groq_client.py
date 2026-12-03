from unittest.mock import Mock

import pytest
import requests

from .groq_client import GROQ_CHAT_URL, ProviderError, complete


def call_with(session):
    return complete(
        session, "test-key", model="openai/gpt-oss-20b", prompt="grid prompt",
        temperature=0.7, max_completion_tokens=2048, timeout=10,
    )


def test_chat_request_returns_exact_model_content():
    text = '  Explanation\nANSWER: ["R"]\n'
    session = Mock()
    response = session.post.return_value
    response.status_code = 200
    response.json.return_value = {
        "choices": [{"message": {"content": text}, "finish_reason": "stop"}]
    }

    assert call_with(session) == text
    args, kwargs = session.post.call_args
    assert args == (GROQ_CHAT_URL,)
    assert kwargs["headers"] == {"Authorization": "Bearer test-key"}
    assert kwargs["timeout"] == 10
    assert kwargs["allow_redirects"] is False
    assert kwargs["json"] == {
        "model": "openai/gpt-oss-20b",
        "messages": [{"role": "user", "content": "grid prompt"}],
        "temperature": 0.7,
        "max_completion_tokens": 2048,
        "reasoning_effort": "low",
        "include_reasoning": False,
    }


def test_rate_limit_uses_retry_after_without_logging_response_body():
    session = Mock()
    response = session.post.return_value
    response.status_code = 429
    response.headers = {"Retry-After": "5"}
    response.text = "secret error details"

    with pytest.raises(ProviderError) as failure:
        call_with(session)

    assert str(failure.value) == "http_429"
    assert failure.value.retryable is True
    assert failure.value.retry_after == 5


def test_timeout_is_retryable_and_redacts_request_details():
    session = Mock()
    session.post.side_effect = requests.Timeout("private request details")

    with pytest.raises(ProviderError) as failure:
        call_with(session)

    assert str(failure.value) == "timeout"
    assert failure.value.retryable is True


def test_incomplete_response_preserves_partial_model_text():
    session = Mock()
    response = session.post.return_value
    response.status_code = 200
    response.json.return_value = {
        "choices": [{"message": {"content": 'ANSWER: ["R"'}, "finish_reason": "length"}]
    }

    with pytest.raises(ProviderError) as failure:
        call_with(session)

    assert str(failure.value) == "completion_length"
    assert failure.value.raw_output == 'ANSWER: ["R"'
    assert failure.value.retryable is False
