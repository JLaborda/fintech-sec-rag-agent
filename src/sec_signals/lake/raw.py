"""Immutable raw lake writer."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from typing import Any

PROVENANCE_WAIT_ATTEMPTS = 6
PROVENANCE_WAIT_DELAY_SECONDS = 0.5


def raw_object_prefix(cik: str, accession_number: str) -> str:
    return f"raw/edgar/{cik}/{accession_number}"


def write_raw_filing(
    *,
    s3_client: Any,
    bucket: str,
    ticker: str,
    cik: str,
    accession_number: str,
    form: str,
    filing_date: str,
    primary_document: str,
    raw_bytes: bytes,
    source_urls: list[str],
) -> str:
    prefix = raw_object_prefix(cik, accession_number)
    doc_key = f"{prefix}/{primary_document}"
    meta_key = f"{prefix}/provenance.json"

    # Never overwrite raw bytes: if object exists, refuse unless identical.
    existing = None
    try:
        existing = s3_client.get_object(Bucket=bucket, Key=doc_key)["Body"].read()
    except Exception:  # noqa: BLE001 — missing object is fine
        existing = None
    if existing is not None and existing != raw_bytes:
        raise FileExistsError(f"raw object already exists with different bytes: s3://{bucket}/{doc_key}")

    # Sidecar-first: SFN ignores provenance.json and runs on the primary document
    # event, so provenance must exist before the primary Object Created fires.
    sidecar = {
        "ticker": ticker,
        "cik": cik,
        "accession_number": accession_number,
        "form": form,
        "filing_date": filing_date,
        "source_urls": source_urls,
        "primary_document": primary_document,
        "ingested_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    s3_client.put_object(
        Bucket=bucket,
        Key=meta_key,
        Body=json.dumps(sidecar, indent=2).encode("utf-8"),
    )
    if existing is None:
        s3_client.put_object(Bucket=bucket, Key=doc_key, Body=raw_bytes)
    return f"s3://{bucket}/{doc_key}"


def _is_missing_object(exc: BaseException) -> bool:
    response = getattr(exc, "response", None)
    if isinstance(response, dict):
        code = str((response.get("Error") or {}).get("Code") or "")
        status = (response.get("ResponseMetadata") or {}).get("HTTPStatusCode")
        if code in {"NoSuchKey", "404", "NotFound"} or status == 404:
            return True
    return type(exc).__name__ in {"NoSuchKey", "404"} or "NoSuchKey" in str(exc)


def load_provenance(
    s3_client: Any,
    bucket: str,
    cik: str,
    accession_number: str,
    *,
    attempts: int = PROVENANCE_WAIT_ATTEMPTS,
    delay_seconds: float = PROVENANCE_WAIT_DELAY_SECONDS,
) -> dict[str, Any]:
    """Load the sidecar, waiting briefly if the primary-document event arrived first."""
    key = f"{raw_object_prefix(cik, accession_number)}/provenance.json"
    last_exc: BaseException | None = None
    for attempt in range(1, max(1, attempts) + 1):
        try:
            body = s3_client.get_object(Bucket=bucket, Key=key)["Body"].read()
            return json.loads(body)
        except Exception as exc:  # noqa: BLE001 — retry only a missing sidecar
            last_exc = exc
            if not _is_missing_object(exc) or attempt >= attempts:
                raise
            time.sleep(delay_seconds)
    assert last_exc is not None
    raise last_exc


def load_primary_text(
    s3_client: Any, bucket: str, cik: str, accession_number: str, primary_document: str
) -> str:
    key = f"{raw_object_prefix(cik, accession_number)}/{primary_document}"
    return s3_client.get_object(Bucket=bucket, Key=key)["Body"].read().decode("utf-8", errors="replace")
