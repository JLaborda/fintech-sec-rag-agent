"""Wait for the demo-index-emit run started by a V filing upload."""

from __future__ import annotations

import json
import os
import time
from datetime import UTC, datetime
from typing import Any

import boto3

TERMINAL_FAILURES = {"FAILED", "TIMED_OUT", "ABORTED"}
LOG_GROUP = "/sec-signals/demo"
SCHEMA_NAME = "signal-emission.schema.json"


def execution_key(detail: dict[str, Any]) -> str:
    payload = json.loads(detail.get("input") or "{}")
    return str(payload.get("key") or "")


def is_filing_execution(detail: dict[str, Any], started: datetime) -> bool:
    """Provenance sidecars start demo-index-emit and succeed without running the worker."""
    key = execution_key(detail)
    if not key or key.endswith("/provenance.json"):
        return False
    start = detail["startDate"]
    if start.tzinfo is None:
        start = start.replace(tzinfo=UTC)
    return start >= started


def schema_file_not_found(events: list[dict[str, Any]]) -> bool:
    for event in events:
        message = str(event.get("message") or "")
        if "FileNotFoundError" in message and SCHEMA_NAME in message:
            return True
    return False


def _parse_started(raw: str) -> datetime:
    return datetime.fromisoformat(raw.replace("Z", "+00:00"))


def wait_for_filing_execution(
    sfn: Any,
    state_machine_arn: str,
    started: datetime,
    *,
    timeout_seconds: int = 5400,
    sleep_seconds: int = 20,
) -> dict[str, Any]:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        listed = sfn.list_executions(stateMachineArn=state_machine_arn, maxResults=20)
        for item in listed.get("executions", []):
            detail = sfn.describe_execution(executionArn=item["executionArn"])
            if not is_filing_execution(detail, started):
                continue
            status = detail["status"]
            if status == "SUCCEEDED":
                return detail
            if status in TERMINAL_FAILURES:
                raise SystemExit(
                    f"demo-index-emit ended as {status} ({detail['executionArn']})"
                )
            break
        time.sleep(sleep_seconds)
    raise SystemExit("demo-index-emit did not reach SUCCEEDED")


def assert_no_schema_file_not_found(logs: Any, start_ms: int) -> None:
    kwargs: dict[str, Any] = {
        "logGroupName": LOG_GROUP,
        "startTime": start_ms,
        "filterPattern": f'"FileNotFoundError" "{SCHEMA_NAME}"',
    }
    events: list[dict[str, Any]] = []
    while True:
        page = logs.filter_log_events(**kwargs)
        events.extend(page.get("events") or [])
        token = page.get("nextToken")
        if not token:
            break
        kwargs["nextToken"] = token
    if schema_file_not_found(events):
        raise SystemExit(
            "CloudWatch /sec-signals/demo shows FileNotFoundError "
            "for signal-emission.schema.json"
        )


def main() -> None:
    started = _parse_started(os.environ["INGEST_STARTED"])
    state_machine_arn = os.environ["STATE_MACHINE_ARN"]
    sfn = boto3.client("stepfunctions")
    logs = boto3.client("logs")
    execution = wait_for_filing_execution(sfn, state_machine_arn, started)
    start_ms = int(execution["startDate"].timestamp() * 1000)
    assert_no_schema_file_not_found(logs, start_ms)
    print(
        "demo-index-emit SUCCEEDED "
        f"({execution['executionArn']}); no schema FileNotFoundError"
    )


if __name__ == "__main__":
    main()
