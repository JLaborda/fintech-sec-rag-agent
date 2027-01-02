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
