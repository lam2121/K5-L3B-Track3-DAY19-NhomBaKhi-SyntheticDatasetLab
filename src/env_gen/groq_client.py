"""One Groq Chat Completions request, without implicit retries."""

from math import isfinite

import requests


# https://console.groq.com/docs/api-reference
GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_MODEL = "openai/gpt-oss-20b"


class ProviderError(RuntimeError):
    """A request failure with a log-safe reason and optional partial response."""

    def __init__(
        self,
        reason: str,
        *,
        retryable: bool = False,
        retry_after: float | None = None,
        stop_batch: bool = False,
        raw_output: str = "",
    ):
        super().__init__(reason)
        self.retryable = retryable
        self.retry_after = retry_after
        self.stop_batch = stop_batch
        self.raw_output = raw_output


def _retry_after_seconds(response: requests.Response) -> float | None:
    # Groq reports seconds in Retry-After: https://console.groq.com/docs/rate-limits
    try:
        seconds = float(response.headers.get("Retry-After", ""))
    except ValueError:
        return None
    return seconds if isfinite(seconds) and seconds >= 0 else None


def complete(
    session: requests.Session,
    api_key: str,
    *,
    model: str,
    prompt: str,
    temperature: float,
    max_completion_tokens: int,
    timeout: float,
) -> str:
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "max_completion_tokens": max_completion_tokens,
    }
    if model in {DEFAULT_MODEL, "openai/gpt-oss-120b"}:
        payload.update(reasoning_effort="low", include_reasoning=False)

    try:
        # https://requests.readthedocs.io/en/latest/user/quickstart/#timeouts
        response = session.post(
            GROQ_CHAT_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            json=payload,
            timeout=timeout,
            allow_redirects=False,
        )
    except requests.Timeout:
        raise ProviderError("timeout", retryable=True) from None
    except requests.ConnectionError:
        raise ProviderError("connection_error", retryable=True) from None
    except requests.RequestException:
        raise ProviderError("request_error", stop_batch=True) from None

    status = response.status_code
    if not 200 <= status < 300:
        retryable = status == 429 or 500 <= status < 600
        raise ProviderError(
            f"http_{status}",
            retryable=retryable,
            retry_after=_retry_after_seconds(response) if status == 429 else None,
            stop_batch=status == 429 or not retryable,
        )

    try:
        choice = response.json()["choices"][0]
        content = choice["message"]["content"]
        finish_reason = choice["finish_reason"]
    except (ValueError, TypeError, KeyError, IndexError):
        raise ProviderError("invalid_api_response") from None
    if content is not None and not isinstance(content, str):
        raise ProviderError("invalid_api_response")
    text = content if content is not None else ""
    if finish_reason != "stop":
        reason = "completion_length" if finish_reason == "length" else "incomplete_completion"
        raise ProviderError(reason, raw_output=text)
    return text
