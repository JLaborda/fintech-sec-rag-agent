"""Unit tests for verify-sec-signals evidence helpers."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / ".cursor" / "skills" / "verify-sec-signals" / "verify_evidence.py"
FIXTURE = ROOT / "fixtures" / "emissions" / "valid_ok_mix.json"


def _load():
    spec = importlib.util.spec_from_file_location("verify_evidence", MODULE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_validate_emission_accepts_repo_fixture() -> None:
    evidence = _load()
    result = evidence.validate_emission_payload(json.loads(FIXTURE.read_text(encoding="utf-8")))
    assert result["ok"] is True
    assert result["ticker"] == "V"
    assert result["factor_count"] == 5


def test_validate_emission_rejects_missing_disclaimer() -> None:
    evidence = _load()
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    payload["disclaimer"] = ""
    result = evidence.validate_emission_payload(payload)
    assert result["ok"] is False
    assert "disclaimer" in result["error"].lower()


def test_summarize_evidence_requires_core_artifacts(tmp_path: Path) -> None:
    evidence = _load()
    summary = evidence.summarize_evidence_dir(tmp_path)
    assert summary["ok"] is False
    assert "terminal.cast" in summary["missing"]


def test_summarize_evidence_reports_present_artifacts(tmp_path: Path) -> None:
    evidence = _load()
    for name in (
        "terminal.cast",
        "terminal.gif",
        "terminal.png",
        "doctor.txt",
        "verdict.json",
    ):
        (tmp_path / name).write_text("ok", encoding="utf-8")
    summary = evidence.summarize_evidence_dir(tmp_path)
    assert summary["ok"] is True
    assert summary["missing"] == []


def test_aws_tier_stops_without_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    evidence = _load()
    monkeypatch.delenv("AWS_ACCESS_KEY_ID", raising=False)
    monkeypatch.delenv("AWS_SECRET_ACCESS_KEY", raising=False)
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    status = evidence.aws_tier_status(identity_arn=None)
    assert status["aws_ready"] is False
    assert status["reason"] == "missing_credentials"


def test_aws_tier_requires_grok_verify_user() -> None:
    evidence = _load()
    status = evidence.aws_tier_status(
        identity_arn="arn:aws:iam::084032333730:user/someone-else",
        credentials_present=True,
    )
    assert status["aws_ready"] is False
    assert status["reason"] == "unexpected_principal"


def test_aws_tier_accepts_grok_verify() -> None:
    evidence = _load()
    status = evidence.aws_tier_status(
        identity_arn="arn:aws:iam::084032333730:user/grok-verify",
        credentials_present=True,
    )
    assert status["aws_ready"] is True
    assert status["reason"] == "ok"


def test_chunk_count_from_search_reads_total_and_hits() -> None:
    evidence = _load()
    assert evidence.chunk_count_from_search({"hits": {"total": 3, "hits": [{}, {}]}}) == 3
    assert (
        evidence.chunk_count_from_search(
            {"hits": {"total": {"value": 4, "relation": "eq"}, "hits": [{}]}}
        )
        == 4
    )
    assert evidence.chunk_count_from_search({"hits": {"hits": [{}, {}, {}]}}) == 3
    assert evidence.chunk_count_from_search({}) == 0


def test_accession_chunk_search_body_filters_accession() -> None:
    evidence = _load()
    body = evidence.accession_chunk_search_body("verify-20270102T000000Z")
    assert body["query"]["term"]["accession_number"] == "verify-20270102T000000Z"
    assert body["size"] == 1000


def test_collection_endpoint_from_batch_normalizes_https() -> None:
    evidence = _load()
    endpoint = evidence.collection_endpoint_from_batch(
        {"collectionDetails": [{"collectionEndpoint": "abc.eu-west-1.aoss.amazonaws.com"}]}
    )
    assert endpoint == "https://abc.eu-west-1.aoss.amazonaws.com"


def test_pick_debug_signal_key_prefers_pipeline_version() -> None:
    evidence = _load()
    expected = evidence.expected_debug_signal_key(
        ticker="V",
        accession_number="verify-1",
    )
    picked = evidence.pick_debug_signal_key(
        ["signals/0.1.0/V/verify-1/other.json", expected],
        ticker="V",
        accession_number="verify-1",
    )
    assert picked == expected


def test_pick_debug_signal_key_fails_when_missing() -> None:
    evidence = _load()
    with pytest.raises(ValueError, match="no debug signal JSON"):
        evidence.pick_debug_signal_key([], ticker="V", accession_number="verify-1")


def test_aws_side_effect_verdict_fails_on_zero_chunks_or_invalid_schema() -> None:
    evidence = _load()
    zero = evidence.aws_side_effect_verdict(
        execution_status="SUCCEEDED",
        chunk_count=0,
        schema_ok=True,
        accession_number="verify-1",
        signal_key="signals/0.1.0/V/verify-1/0.1.0.json",
    )
    assert zero["ok"] is False
    invalid = evidence.aws_side_effect_verdict(
        execution_status="SUCCEEDED",
        chunk_count=2,
        schema_ok=False,
        accession_number="verify-1",
        signal_key="signals/0.1.0/V/verify-1/0.1.0.json",
    )
    assert invalid["ok"] is False
    passed = evidence.aws_side_effect_verdict(
        execution_status="SUCCEEDED",
        chunk_count=2,
        schema_ok=True,
        accession_number="verify-1",
        signal_key="signals/0.1.0/V/verify-1/0.1.0.json",
    )
    assert passed["ok"] is True
    assert passed["aws_tier"] == "PASS"
