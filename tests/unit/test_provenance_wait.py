"""Worker waits briefly for provenance.json when the filing event wins the race."""

from __future__ import annotations

import json

import pytest
from botocore.exceptions import ClientError

from sec_signals.lake.raw import load_provenance


def _missing() -> ClientError:
    return ClientError(
        {
            "Error": {"Code": "NoSuchKey", "Message": "The specified key does not exist."},
            "ResponseMetadata": {"HTTPStatusCode": 404},
        },
        "GetObject",
    )


class _RaceS3:
    def __init__(self, *, misses: int, payload: dict[str, str] | None = None) -> None:
        self.misses = misses
        self.calls = 0
        self.payload = payload or {
            "ticker": "V",
            "cik": "0001403161",
            "accession_number": "0001403161-26-000134",
            "form": "10-K",
            "filing_date": "2026-09-30",
            "primary_document": "v-20260930.htm",
        }

    def get_object(self, *, Bucket: str, Key: str):  # noqa: ANN003
        self.calls += 1
        if self.calls <= self.misses:
            raise _missing()
        body = json.dumps(self.payload).encode("utf-8")

        class _Body:
            def read(self_inner):  # noqa: ANN001
                return body

        return {"Body": _Body()}


def test_load_provenance_waits_until_sidecar_appears(monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps: list[float] = []
    monkeypatch.setattr("sec_signals.lake.raw.time.sleep", lambda seconds: sleeps.append(seconds))
    s3 = _RaceS3(misses=2)
    provenance = load_provenance(s3, "lake", "0001403161", "0001403161-26-000134")
    assert provenance["ticker"] == "V"
    assert s3.calls == 3
    assert sleeps == [0.5, 0.5]


def test_load_provenance_raises_after_brief_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("sec_signals.lake.raw.time.sleep", lambda seconds: None)
    s3 = _RaceS3(misses=20)
    with pytest.raises(ClientError, match="NoSuchKey"):
        load_provenance(s3, "lake", "0001403161", "0001403161-26-000134")
    assert s3.calls == 6


def test_load_provenance_does_not_retry_other_s3_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps: list[float] = []
    monkeypatch.setattr("sec_signals.lake.raw.time.sleep", lambda seconds: sleeps.append(seconds))

    class _Denied:
        def get_object(self, *, Bucket: str, Key: str):  # noqa: ANN003
            raise ClientError(
                {
                    "Error": {"Code": "AccessDenied", "Message": "denied"},
                    "ResponseMetadata": {"HTTPStatusCode": 403},
                },
                "GetObject",
            )

    with pytest.raises(ClientError, match="AccessDenied"):
        load_provenance(_Denied(), "lake", "0001403161", "0001403161-26-000134")
    assert sleeps == []
