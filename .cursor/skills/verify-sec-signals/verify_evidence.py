"""Schema checks, AWS-tier gating, and evidence summaries for verify-sec-signals."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

import boto3

from sec_signals.lake.signals import debug_signal_key
from sec_signals.models.emission import FACTOR_SCHEMA_VERSION
from sec_signals.retrieve.aoss_signed import build_aoss_client
from sec_signals.validate.emission_validator import validate_and_drop_uncited
from sec_signals.version import MODEL_OR_PIPELINE_VERSION

REQUIRED_ARTIFACTS = (
    "terminal.cast",
    "terminal.gif",
    "terminal.png",
    "doctor.txt",
    "verdict.json",
)
GROK_VERIFY_SUFFIX = ":user/grok-verify"
DEFAULT_COLLECTION_NAME = "demo-chunks"
DEFAULT_INDEX_NAME = "sec-10k-chunks"
DEFAULT_LAKE_BUCKET = "demo-sec-signals-lake"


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


def accession_chunk_search_body(accession_number: str) -> dict[str, Any]:
    return {
        "size": 1000,
        "query": {"term": {"accession_number": accession_number}},
        "_source": False,
        "track_total_hits": True,
    }


def chunk_count_from_search(result: dict[str, Any]) -> int:
    hits = result.get("hits") if isinstance(result, dict) else None
    if not isinstance(hits, dict):
        return 0
    raw_hits = hits.get("hits") or []
    hit_len = len(raw_hits) if isinstance(raw_hits, list) else 0
    total = hits.get("total")
    counted = 0
    if isinstance(total, int):
        counted = total
    elif isinstance(total, dict) and isinstance(total.get("value"), int):
        counted = int(total["value"])
    return max(counted, hit_len)


def collection_endpoint_from_batch(payload: dict[str, Any]) -> str:
    details = payload.get("collectionDetails") or payload.get("collection_details") or []
    if not details:
        raise ValueError("demo-chunks collection details missing")
    first = details[0] if isinstance(details[0], dict) else {}
    endpoint = str(first.get("collectionEndpoint") or first.get("collection_endpoint") or "")
    if not endpoint:
        raise ValueError("demo-chunks collection endpoint missing")
    if not endpoint.startswith("http"):
        endpoint = f"https://{endpoint}"
    return endpoint.rstrip("/")


def expected_debug_signal_key(*, ticker: str, accession_number: str) -> str:
    return debug_signal_key(
        ticker=ticker,
        accession_number=accession_number,
        pipeline_version=MODEL_OR_PIPELINE_VERSION,
        factor_schema_version=FACTOR_SCHEMA_VERSION,
    )


def pick_debug_signal_key(
    keys: list[str],
    *,
    ticker: str,
    accession_number: str,
) -> str:
    expected = expected_debug_signal_key(ticker=ticker, accession_number=accession_number)
    if expected in keys:
        return expected
    prefix = f"signals/{FACTOR_SCHEMA_VERSION}/{ticker}/{accession_number}/"
    json_keys = sorted(key for key in keys if key.startswith(prefix) and key.endswith(".json"))
    if not json_keys:
        raise ValueError(f"no debug signal JSON under {prefix}")
    return json_keys[-1]


def aws_side_effect_verdict(
    *,
    execution_status: str,
    chunk_count: int,
    schema_ok: bool,
    accession_number: str,
    signal_key: str | None,
) -> dict[str, Any]:
    chunks_ok = chunk_count > 0
    ok = execution_status == "SUCCEEDED" and chunks_ok and schema_ok
    return {
        "tier": "aws",
        "aws_tier": "PASS" if ok else "FAIL",
        "ok": ok,
        "execution_status": execution_status,
        "accession_number": accession_number,
        "chunk_count": chunk_count,
        "chunks_ok": chunks_ok,
        "schema_ok": schema_ok,
        "signal_key": signal_key,
        "notes": (
            "Collected AOSS chunk count and validated the lake debug signal JSON."
            if ok
            else "AWS side-effect collection failed: need SUCCEEDED, chunks > 0, and valid JSON."
        ),
    }


def collect_aws_side_effects(
    *,
    evidence_dir: Path,
    accession_number: str,
    ticker: str,
    region: str,
    bucket: str,
    collection_name: str = DEFAULT_COLLECTION_NAME,
    execution_status: str = "SUCCEEDED",
) -> dict[str, Any]:
    """Read-only AOSS count + lake download. Does not start executions or write AWS data."""
    evidence_dir.mkdir(parents=True, exist_ok=True)
    aoss = boto3.client("opensearchserverless", region_name=region)
    batch = aoss.batch_get_collection(names=[collection_name])
    write_json(evidence_dir / "aoss-demo-chunks.json", batch)
    endpoint = collection_endpoint_from_batch(batch)

    client = build_aoss_client(endpoint=endpoint, region=region, index_name=DEFAULT_INDEX_NAME)
    search = client.search(
        index=DEFAULT_INDEX_NAME,
        body=accession_chunk_search_body(accession_number),
    )
    chunk_count = chunk_count_from_search(search if isinstance(search, dict) else {})
    chunk_payload = {
        "accession_number": accession_number,
        "chunk_count": chunk_count,
        "collection": collection_name,
        "index": DEFAULT_INDEX_NAME,
        "endpoint": endpoint,
    }
    write_json(evidence_dir / "aoss-chunk-count.json", chunk_payload)

    s3 = boto3.client("s3", region_name=region)
    prefix = f"signals/{FACTOR_SCHEMA_VERSION}/{ticker}/{accession_number}/"
    listed = s3.list_objects_v2(Bucket=bucket, Prefix=prefix)
    keys = [item["Key"] for item in listed.get("Contents") or [] if "Key" in item]
    signal_key: str | None = None
    schema_result: dict[str, Any] = {
        "ok": False,
        "error": "debug signal JSON was not downloaded",
        "ticker": None,
        "factor_count": 0,
    }
    try:
        signal_key = pick_debug_signal_key(keys, ticker=ticker, accession_number=accession_number)
        body = s3.get_object(Bucket=bucket, Key=signal_key)["Body"].read()
        emission_path = evidence_dir / "emission.json"
        emission_path.write_bytes(body)
        payload = json.loads(body.decode("utf-8"))
        schema_result = validate_emission_payload(payload)
    except Exception as exc:  # noqa: BLE001 — collection records the failure in verdict.json
        schema_result = {
            "ok": False,
            "error": str(exc),
            "ticker": None,
            "factor_count": 0,
        }
    write_json(evidence_dir / "schema-check.json", schema_result)

    verdict = aws_side_effect_verdict(
        execution_status=execution_status,
        chunk_count=chunk_count,
        schema_ok=schema_result.get("ok") is True,
        accession_number=accession_number,
        signal_key=signal_key,
    )
    write_json(evidence_dir / "verdict.json", verdict)
    return verdict


def _cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="verify-sec-signals evidence helpers")
    sub = parser.add_subparsers(dest="command", required=True)

    validate = sub.add_parser("validate-file")
    validate.add_argument("--file", required=True)

    summarize = sub.add_parser("summarize")
    summarize.add_argument("--dir", required=True)

    aws_tier = sub.add_parser("aws-tier")
    aws_tier.add_argument("--identity-arn", default="")

    collect = sub.add_parser("collect-aws")
    collect.add_argument("--dir", required=True)
    collect.add_argument("--accession", required=True)
    collect.add_argument("--ticker", default="V")
    collect.add_argument("--region", default="eu-west-1")
    collect.add_argument("--bucket", default=DEFAULT_LAKE_BUCKET)
    collect.add_argument("--collection", default=DEFAULT_COLLECTION_NAME)
    collect.add_argument("--execution-status", default="SUCCEEDED")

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
    if args.command == "collect-aws":
        verdict = collect_aws_side_effects(
            evidence_dir=Path(args.dir),
            accession_number=args.accession,
            ticker=args.ticker,
            region=args.region,
            bucket=args.bucket,
            collection_name=args.collection,
            execution_status=args.execution_status,
        )
        print(json.dumps(verdict, indent=2, sort_keys=True))
        return 0 if verdict["ok"] else 1
    raise AssertionError(f"unhandled command {args.command}")


if __name__ == "__main__":
    raise SystemExit(_cli())
