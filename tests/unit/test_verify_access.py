"""Least-privilege grok-verify bootstrap: IAM user, scoped policy, monthly budget."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / "infra" / "bootstrap" / "verify-access" / "main.tf"
TFVARS_EXAMPLE = ROOT / "infra" / "bootstrap" / "verify-access" / "terraform.tfvars.example"
DEMO = ROOT / "infra" / "envs" / "demo" / "main.tf"
VECTOR = ROOT / "infra" / "modules" / "vector" / "main.tf"
DEMO_CD = ROOT / ".github" / "workflows" / "demo-cd.yml"
TFSTATE = ROOT / "infra" / "bootstrap" / "tfstate" / "main.tf"


def _read(path: Path) -> str:
    assert path.is_file(), f"missing {path.relative_to(ROOT)}"
    return path.read_text(encoding="utf-8")


def test_verify_access_root_matches_bootstrap_provider_conventions() -> None:
    text = _read(VERIFY)
    tfstate = _read(TFSTATE)
    assert 'required_version = ">= 1.10.0"' in text
    assert 'source  = "hashicorp/aws"' in text
    assert 'version = ">= 5.0"' in text
    assert 'default = "eu-west-1"' in text
    assert 'backend "' not in text
    assert 'backend "' not in tfstate


def test_grok_verify_user_has_no_login_or_access_key() -> None:
    text = _read(VERIFY)
    assert 'resource "aws_iam_user" "grok_verify"' in text
    assert 'name = "grok-verify"' in text
    assert "aws_iam_user_login_profile" not in text
    assert "aws_iam_access_key" not in text
    assert 'output "user_arn"' in text
    assert 'output "user_name"' in text


def test_verify_policy_scopes_pipeline_storage_models_and_search() -> None:
    text = _read(VERIFY)
    assert "states:StartExecution" in text
    assert "states:DescribeStateMachine" in text
    assert "states:DescribeExecution" in text
    assert "states:GetExecutionHistory" in text
    assert "states:ListExecutions" in text
    assert "states:StopExecution" in text
    assert "demo-index-emit" in text
    assert "logs:Describe*" in text
    assert "logs:Get*" in text
    assert "logs:FilterLogEvents" in text
    assert "logs:StartQuery" in text
    assert "logs:GetQueryResults" in text
    assert "/sec-signals/demo" in text
    assert "s3:ListBucket" in text
    assert "s3:GetObject" in text
    assert "s3:PutObject" in text
    assert "demo-sec-signals-lake" in text
    assert "raw/edgar/*" in text
    assert "bedrock:InvokeModel" in text
    assert "amazon.titan-embed-text-v2:0" in text
    assert "eu.anthropic.claude-haiku-4-5-20251001-v1:0" in text
    assert "anthropic.claude-haiku-4-5-20251001-v1:0" in text
    for region in (
        "eu-central-1",
        "eu-north-1",
        "eu-south-1",
        "eu-south-2",
        "eu-west-1",
        "eu-west-3",
    ):
        assert region in text
    assert "aoss:APIAccessAll" in text
    assert "aoss:ListCollections" in text
    assert "aoss:BatchGetCollection" in text
    assert "demo-chunks" in text
    assert "lambda:Get*" in text
    assert "lambda:List*" in text
    assert "demo-emit" in text
    assert "lambda:InvokeFunction" not in text
    assert "ecr:Describe*" in text
    assert "ecr:List*" in text
    assert "ecr:GetAuthorizationToken" not in text
    assert "ecr:BatchGetImage" not in text


def test_verify_policy_explicit_deny_does_not_block_allowed_reads() -> None:
    text = _read(VERIFY)
    deny_at = text.index('sid    = "DenyDestructiveAndPrivileged"')
    deny = text[deny_at:]
    assert 'effect = "Deny"' in deny
    for action in (
        "iam:*",
        "sts:AssumeRole",
        "organizations:*",
        "ec2:*",
        "ecs:RunTask",
        "ecs:CreateService",
        "ecs:UpdateService",
        "sagemaker:*",
        "aoss:CreateCollection",
        "aoss:DeleteCollection",
        "*:Delete*",
    ):
        assert action in deny
    for allowed in (
        "states:StartExecution",
        "states:StopExecution",
        "s3:PutObject",
        "s3:GetObject",
        "bedrock:InvokeModel",
        "aoss:APIAccessAll",
        "logs:FilterLogEvents",
    ):
        assert allowed not in deny.split("resources", 1)[0]


def test_monthly_budget_requires_email_and_defaults_to_twenty_usd() -> None:
    text = _read(VERIFY)
    example = _read(TFVARS_EXAMPLE)
    assert 'resource "aws_budgets_budget" "monthly"' in text
    assert 'variable "monthly_budget_usd"' in text
    assert "default     = 20" in text or "default = 20" in text
    assert 'variable "budget_notification_email"' in text
    email_block = text.split('variable "budget_notification_email"', 1)[1].split("variable ", 1)[0]
    assert "default" not in email_block
    assert "GREATER_THAN" in text
    assert "ACTUAL" in text
    assert "FORECASTED" in text
    assert "80" in text
    assert "100" in text
    assert "budget_notification_email" in example
    assert "owner@example.com" in example
    assert "@" in example


def test_demo_env_optionally_grants_verify_user_aoss_read() -> None:
    demo = _read(DEMO)
    vector = _read(VECTOR)
    demo_cd = _read(DEMO_CD)
    assert 'variable "verify_principal_arn"' in demo
    verify_var = demo.split('variable "verify_principal_arn"', 1)[1].split("variable ", 1)[0]
    assert 'default     = ""' in verify_var or 'default = ""' in verify_var
    assert "verify_principal_arn" in demo
    assert 'variable "read_only_principal_arns"' in vector
    assert "aoss:ReadDocument" in vector
    assert "read_only_principal_arns" in vector
    write_block = vector.split('resource "aws_opensearchserverless_access_policy" "data"', 1)[1]
    assert "aoss:WriteDocument" in write_block
    assert "verify_principal_arn" in demo_cd
    assert "grok-verify" in demo_cd
