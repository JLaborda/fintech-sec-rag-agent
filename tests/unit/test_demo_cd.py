"""On-demand demo CD: workflow, remote state, and OIDC stay within spec 005."""

import importlib.util
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "demo-cd.yml"
CI = ROOT / ".github" / "workflows" / "ci.yml"
BACKEND = ROOT / "infra" / "envs" / "demo" / "backend.tf"
DEMO = ROOT / "infra" / "envs" / "demo" / "main.tf"
LAKE = ROOT / "infra" / "modules" / "lake" / "main.tf"
TFSTATE = ROOT / "infra" / "bootstrap" / "tfstate" / "main.tf"
OIDC = ROOT / "infra" / "bootstrap" / "github-oidc" / "main.tf"
E2E = ROOT / "docs" / "phase1-e2e-aws.md"

STATE_BUCKET = "fintech-sec-rag-tfstate-084032333730"
LAMBDA_ZIP_KEY = "demo/lambda/emit_lambda.zip"
PROMOTE_MSG = "main does not yet contain the live stack; promote develop first"
_WAITER_SPEC = importlib.util.spec_from_file_location(
    "demo_cd_wait_index_emit",
    ROOT / "scripts" / "demo_cd_wait_index_emit.py",
)
assert _WAITER_SPEC is not None and _WAITER_SPEC.loader is not None
WAITER = importlib.util.module_from_spec(_WAITER_SPEC)
_WAITER_SPEC.loader.exec_module(WAITER)


def _read(path: Path) -> str:
    assert path.is_file(), f"missing {path.relative_to(ROOT)}"
    return path.read_text(encoding="utf-8")


def test_demo_cd_is_workflow_dispatch_only() -> None:
    text = _read(WORKFLOW)
    assert "workflow_dispatch:" in text
    assert "\n  push:" not in text
    assert "pull_request:" not in text
    assert "schedule:" not in text


def test_demo_cd_inputs_are_action_and_branch() -> None:
    text = _read(WORKFLOW)
    assert "action:" in text
    assert "- create" in text
    assert "- destroy" in text
    assert "branch:" in text
    assert "- develop" in text
    assert "- main" in text
    assert "ref: ${{ inputs.branch }}" in text


def test_demo_cd_uses_oidc_and_not_long_lived_keys() -> None:
    text = _read(WORKFLOW)
    assert "id-token: write" in text
    assert "contents: read" in text
    assert "aws-actions/configure-aws-credentials@" in text
    assert "role-to-assume: ${{ vars.AWS_DEPLOY_ROLE_ARN }}" in text
    assert "aws-region: ${{ vars.AWS_REGION }}" in text
    assert "AWS_ACCESS_KEY_ID" not in text
    assert "AWS_SECRET_ACCESS_KEY" not in text
    assert "secrets.AWS_" not in text


def test_demo_cd_serializes_runs_against_demo_state() -> None:
    text = _read(WORKFLOW)
    assert "group: demo-cd" in text
    assert "cancel-in-progress: false" in text


def test_main_guard_fails_before_apply_when_live_stack_missing() -> None:
    text = _read(WORKFLOW)
    assert PROMOTE_MSG in text
    assert "inputs.branch" in text
    guard_at = text.index(PROMOTE_MSG)
    apply_at = text.index("terraform apply")
    assert guard_at < apply_at


def test_create_applies_demo_then_pushes_image_then_maybe_ingests_v() -> None:
    text = _read(WORKFLOW)
    assert "./scripts/package_emit_lambda.sh" in text
    assert "terraform apply" in text
    assert "lambda_package_path" in text
    assert "docker push" in text
    assert "ecr_repository_url" in text
    assert "raw/edgar/" in text
    assert "sec-signals ingest --tickers V" in text
    assert "V,MA,PYPL,XYZ,COIN" not in text
    assert "SEC_EDGAR_USER_AGENT" in text
    package_at = text.index("./scripts/package_emit_lambda.sh")
    apply_at = text.index("terraform apply")
    push_at = text.index("docker push")
    image_apply_at = text.index("lambda_image_uri")
    ingest_at = text.index("sec-signals ingest --tickers V")
    assert package_at < apply_at < push_at < image_apply_at < ingest_at
    assert "Dockerfile.lambda" in text
    assert "${repo}:emit" in text


def test_emit_lambda_image_build_omits_provenance_attestation() -> None:
    """Lambda rejects an OCI index that carries a BuildKit provenance attestation."""
    text = _read(WORKFLOW)
    start = text.index("Build and push worker image")
    end = text.index("Point emit Lambda at the local-embedding image")
    step = text[start:end]
    emit_line = next(line for line in step.splitlines() if "Dockerfile.lambda" in line)
    worker_line = next(
        line for line in step.splitlines() if "docker build" in line and "${repo}:latest" in line
    )
    for line in (worker_line, emit_line):
        assert "--platform linux/amd64" in line
        assert "--provenance=false" in line
        assert "--sbom=false" in line
    assert "docker push" in step


def test_create_uploads_emit_zip_to_state_bucket_before_apply() -> None:
    """Direct CreateFunction upload fails above 50 MB; the zip must already be in S3."""
    text = _read(WORKFLOW)
    oidc = _read(OIDC)
    assert "aws s3 cp" in text
    assert STATE_BUCKET in text
    assert LAMBDA_ZIP_KEY in text
    assert "lambda_s3_bucket" in text
    assert "lambda_s3_key" in text
    assert "demo-sec-signals-lake" not in text
    package_at = text.index("./scripts/package_emit_lambda.sh")
    upload_at = text.index("aws s3 cp")
    apply_at = text.index("terraform apply")
    assert package_at < upload_at < apply_at
    assert "s3:PutObject" in oidc
    assert STATE_BUCKET in oidc


def test_create_waits_for_sfn_success_and_schema_log() -> None:
    text = _read(WORKFLOW)
    waiter = _read(ROOT / "scripts" / "demo_cd_wait_index_emit.py")
    assert "demo_cd_wait_index_emit.py" in text
    assert "demo-index-emit" in waiter
    assert "SUCCEEDED" in waiter
    assert "FAILED" in waiter
    assert "TIMED_OUT" in waiter
    assert "ABORTED" in waiter
    assert "FileNotFoundError" in waiter
    assert "signal-emission.schema.json" in waiter
    assert "/sec-signals/demo" in waiter
    assert "provenance.json" in waiter
    assert WAITER.wait_for_filing_execution.__kwdefaults__ is not None
    assert WAITER.wait_for_filing_execution.__kwdefaults__["timeout_seconds"] == 600
    assert "5400" not in waiter


def test_create_and_destroy_are_separate_jobs() -> None:
    text = _read(WORKFLOW)
    assert "inputs.action == 'create'" in text
    assert "inputs.action == 'destroy'" in text
    create_at = text.index("inputs.action == 'create'")
    destroy_at = text.index("inputs.action == 'destroy'")
    assert create_at < destroy_at
    destroy_block = text[destroy_at:]
    assert "terraform destroy" in destroy_block
    assert "terraform apply" not in destroy_block
    assert "docker push" not in destroy_block
    assert "sec-signals ingest" not in destroy_block
    create_block = text[create_at:destroy_at]
    assert "terraform destroy" not in create_block
    assert "demo-chunks" in destroy_block
    assert '-var="aws_region=eu-west-1"' in destroy_block
    assert "lambda_package_path" not in destroy_block


def test_ci_workflow_stays_tests_only() -> None:
    text = _read(CI)
    assert "terraform apply" not in text
    assert "terraform destroy" not in text
    assert "docker push" not in text
    assert "workflow_dispatch" not in text
    assert "pytest tests/contract tests/unit" in text


def test_demo_backend_is_remote_s3_outside_the_lake() -> None:
    backend = _read(BACKEND)
    demo = _read(DEMO)
    assert 'backend "s3"' in backend
    assert STATE_BUCKET in backend
    assert "demo/terraform.tfstate" in backend
    assert "encrypt" in backend
    assert "use_lockfile" in backend
    assert "demo-sec-signals-lake" not in backend
    assert 'required_version = ">= 1.10.0"' in demo


def test_tfstate_bootstrap_bucket_is_not_the_demo_lake() -> None:
    text = _read(TFSTATE)
    assert STATE_BUCKET in text
    assert "demo-sec-signals-lake" not in text
    assert "prevent_destroy" in text
    assert "aws_s3_bucket_versioning" in text


def test_github_oidc_role_trusts_develop_and_main_without_access_keys() -> None:
    text = _read(OIDC)
    assert "token.actions.githubusercontent.com" in text
    assert "sts.amazonaws.com" in text
    assert "repo:JLaborda/fintech-sec-rag-agent:ref:refs/heads/develop" in text
    assert "repo:JLaborda/fintech-sec-rag-agent:ref:refs/heads/main" in text
    assert "repo:JLaborda@15078416/fintech-sec-rag-agent@1448252236:ref:refs/heads/develop" in text
    assert "repo:JLaborda@15078416/fintech-sec-rag-agent@1448252236:ref:refs/heads/main" in text
    assert "aws_iam_access_key" not in text
    assert "aws_iam_user" not in text
    assert STATE_BUCKET in text
    assert "demo-sec-signals-lake" in text


def test_lake_bucket_can_be_destroyed_with_objects() -> None:
    text = _read(LAKE)
    assert "force_destroy" in text


def test_filing_execution_ignores_provenance_sidecar() -> None:
    started = datetime(2026, 12, 31, 12, 0, tzinfo=UTC)
    provenance = {
        "input": '{"bucket":"demo-sec-signals-lake","key":"raw/edgar/1/acc/provenance.json"}',
        "startDate": started,
        "status": "SUCCEEDED",
    }
    filing = {
        "input": '{"bucket":"demo-sec-signals-lake","key":"raw/edgar/1/acc/v-10k.htm"}',
        "startDate": started,
        "status": "RUNNING",
    }
    assert WAITER.is_filing_execution(provenance, started) is False
    assert WAITER.is_filing_execution(filing, started) is True
    assert WAITER.schema_file_not_found(
        [{"message": "FileNotFoundError: signal-emission.schema.json"}]
    )
    assert WAITER.schema_file_not_found([{"message": "index complete"}]) is False


def test_step_functions_retries_only_transient_ecs_launch_errors() -> None:
    text = _read(ROOT / "infra" / "modules" / "compute" / "main.tf")
    assert '"States.ALL"' not in text
    assert "MaxAttempts     = 4" not in text
    assert "AmazonECS.Unknown" in text
    assert "ECS.AmazonECSException" in text
    assert "MaxAttempts     = 1" in text


def test_worker_image_bakes_local_embedding_model() -> None:
    text = _read(ROOT / "Dockerfile")
    assert "BAAI/bge-small-en-v1.5" in text
    assert "FASTEMBED_CACHE_PATH" in text
    assert "local_files_only" in text
    assert ".[local-embed]" in text
    lambda_docker = _read(ROOT / "Dockerfile.lambda")
    assert "BAAI/bge-small-en-v1.5" in lambda_docker
    assert "handlers.lambda_handler" in lambda_docker
    assert ".[local-embed]" in lambda_docker


def test_e2e_doc_describes_dispatch_and_keeps_manual_fallback() -> None:
    text = _read(E2E)
    assert "workflow_dispatch" in text or "demo-cd" in text
    assert "terraform apply" in text
    assert "AWS_DEPLOY_ROLE_ARN" in text
    assert "SEC_EDGAR_USER_AGENT" in text
    assert "migrate-state" in text
