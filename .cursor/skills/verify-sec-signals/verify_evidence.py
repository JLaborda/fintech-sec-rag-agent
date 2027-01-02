"""Schema checks, AWS-tier gating, and evidence summaries for verify-sec-signals."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

from sec_signals.validate.emission_validator import validate_and_drop_uncited

REQUIRED_ARTIFACTS = (
    "terminal.cast",
    "terminal.gif",
    "terminal.png",
    "doctor.txt",
    "verdict.json",
)
GROK_VERIFY_SUFFIX = ":user/grok-verify"


def validate_emission_payload(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        emission = validate_and_drop_uncited(payload)
    except Exception as exc:  # noqa: BLE001 — verification reports the validator error
        return {"ok": False, "error": str(exc), "ticker": None, "factor_count": 0}
    return {
        "ok": True,
        "error": None,
        "ticker": emission.ticker.value,
        "factor_count": len(emission.factors),
        "accession_number": emission.accession_number,
    }


def summarize_evidence_dir(path: Path) -> dict[str, Any]:
    missing = [name for name in REQUIRED_ARTIFACTS if not (path / name).is_file()]
    present = sorted(item.name for item in path.iterdir()) if path.is_dir() else []
    return {
        "ok": not missing,
        "missing": missing,
        "present": present,
        "path": str(path),
    }


def credentials_present() -> bool:
    if os.getenv("AWS_ACCESS_KEY_ID") and os.getenv("AWS_SECRET_ACCESS_KEY"):
        return True
    return bool(os.getenv("AWS_PROFILE"))


def aws_tier_status(
    *,
    identity_arn: str | None,
    credentials_present: bool | None = None,
) -> dict[str, Any]:
    present = credentials_present if credentials_present is not None else (
        bool(os.getenv("AWS_ACCESS_KEY_ID") and os.getenv("AWS_SECRET_ACCESS_KEY"))
        or bool(os.getenv("AWS_PROFILE"))
    )
    if not present:
        return {
            "aws_ready": False,
            "reason": "missing_credentials",
            "message": "AWS credentials are missing. Stop the AWS tier.",
        }
    if not identity_arn:
        return {
            "aws_ready": False,
            "reason": "identity_unavailable",
            "message": "aws sts get-caller-identity did not return an ARN.",
        }
    if not identity_arn.endswith(GROK_VERIFY_SUFFIX):
        return {
            "aws_ready": False,
            "reason": "unexpected_principal",
            "message": f"Caller is {identity_arn}, expected IAM user grok-verify.",
        }
    return {"aws_ready": True, "reason": "ok", "message": "grok-verify identity confirmed."}


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="verify-sec-signals evidence helpers")
    sub = parser.add_subparsers(dest="command", required=True)

    validate = sub.add_parser("validate-file")
    validate.add_argument("--file", required=True)

    summarize = sub.add_parser("summarize")
    summarize.add_argument("--dir", required=True)

    aws_tier = sub.add_parser("aws-tier")
    aws_tier.add_argument("--identity-arn", default="")

    args = parser.parse_args(argv)
    if args.command == "validate-file":
        payload = json.loads(Path(args.file).read_text(encoding="utf-8"))
        result = validate_emission_payload(payload)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result["ok"] else 1
    if args.command == "summarize":
        result = summarize_evidence_dir(Path(args.dir))
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result["ok"] else 1
    if args.command == "aws-tier":
        identity = args.identity_arn or None
        result = aws_tier_status(identity_arn=identity)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result["aws_ready"] else 2
    raise AssertionError(f"unhandled command {args.command}")


if __name__ == "__main__":
    raise SystemExit(_cli())
