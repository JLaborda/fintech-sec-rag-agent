"""Bedrock throttling retries with a fake client (no live InvokeModel)."""

from __future__ import annotations

import json
from io import BytesIO

import pytest
from botocore.exceptions import ClientError

from sec_signals.extract.bedrock_converse import BedrockConverseClient
from sec_signals.retrieve.retry import DEFAULT_MAX_ATTEMPTS
from sec_signals.retrieve.titan_embed import TitanEmbedClient


def _client_error(
    code: str,
    operation: str,
    message: str,
    *,
    status: int,
) -> ClientError:
    return ClientError(
        {
            "Error": {"Code": code, "Message": message},
            "ResponseMetadata": {"HTTPStatusCode": status},
        },
        operation,
    )


def _throttling(operation: str) -> ClientError:
    return _client_error(
        "ThrottlingException",
        operation,
        "Too many requests, please wait before trying again.",
        status=429,
    )


def _embedding_response() -> dict[str, BytesIO]:
    body = json.dumps({"embedding": [0.0] * 1024}).encode("utf-8")
    return {"body": BytesIO(body)}


def _converse_response(text: str = '{"ok": true}') -> dict:
    return {"output": {"message": {"content": [{"text": text}]}}}


class _FakeBedrock:
    def __init__(self, outcomes: list[object], *, operation: str) -> None:
        self._outcomes = list(outcomes)
        self.operation = operation
        self.calls = 0

    def invoke_model(self, **kwargs):  # noqa: ANN003
        assert kwargs["modelId"] == "amazon.titan-embed-text-v2:0"
        return self._next()

    def converse(self, **kwargs):  # noqa: ANN003
        assert kwargs["modelId"] == "eu.anthropic.claude-haiku-4-5-20251001-v1:0"
        return self._next()

    def _next(self):
        self.calls += 1
        if not self._outcomes:
            raise AssertionError("fake Bedrock client received an unexpected extra call")
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


def _pin_backoff(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    sleeps: list[float] = []
    monkeypatch.setattr("sec_signals.retrieve.retry.time.sleep", sleeps.append)
    monkeypatch.setattr("sec_signals.retrieve.retry.random.uniform", lambda _a, b: b)
    return sleeps


def test_titan_embed_retries_throttling_then_succeeds(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeBedrock(
        [_throttling("InvokeModel"), _throttling("InvokeModel"), _embedding_response()],
        operation="InvokeModel",
    )
    sleeps = _pin_backoff(monkeypatch)

    vector = TitanEmbedClient(client=fake).embed("hello")

    assert len(vector) == 1024
    assert fake.calls == 3
    assert sleeps == [0.5, 1.0]


def test_titan_embed_does_not_retry_non_throttling_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeBedrock(
        [_client_error("ValidationException", "InvokeModel", "malformed input", status=400)],
        operation="InvokeModel",
    )
    sleeps = _pin_backoff(monkeypatch)

    with pytest.raises(ClientError) as raised:
        TitanEmbedClient(client=fake).embed("hello")

    assert raised.value.response["Error"]["Code"] == "ValidationException"
    assert fake.calls == 1
    assert sleeps == []


def test_titan_embed_retry_exhausts_after_max_attempts(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeBedrock(
        [_throttling("InvokeModel") for _ in range(DEFAULT_MAX_ATTEMPTS)],
        operation="InvokeModel",
    )
    sleeps = _pin_backoff(monkeypatch)

    with pytest.raises(ClientError) as raised:
        TitanEmbedClient(client=fake).embed("hello")

    assert raised.value.response["Error"]["Code"] == "ThrottlingException"
    assert fake.calls == DEFAULT_MAX_ATTEMPTS
    assert sleeps == [0.5, 1.0, 2.0, 4.0]


def test_haiku_converse_retries_throttling_then_succeeds(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeBedrock(
        [_throttling("Converse"), _converse_response()],
        operation="Converse",
    )
    sleeps = _pin_backoff(monkeypatch)

    text = BedrockConverseClient(client=fake).converse_text("sys", "user")

    assert text == '{"ok": true}'
    assert fake.calls == 2
    assert sleeps == [0.5]


def test_haiku_converse_does_not_retry_non_throttling_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeBedrock(
        [_client_error("AccessDeniedException", "Converse", "not authorized", status=403)],
        operation="Converse",
    )
    sleeps = _pin_backoff(monkeypatch)

    with pytest.raises(ClientError) as raised:
        BedrockConverseClient(client=fake).converse_text("sys", "user")

    assert raised.value.response["Error"]["Code"] == "AccessDeniedException"
    assert fake.calls == 1
    assert sleeps == []
