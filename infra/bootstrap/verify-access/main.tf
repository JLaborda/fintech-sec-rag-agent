terraform {
  required_version = ">= 1.10.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}

variable "aws_region" {
  type    = string
  default = "eu-west-1"
}

variable "lake_bucket_name" {
  type    = string
  default = "demo-sec-signals-lake"
}

variable "aoss_collection_name" {
  type    = string
  default = "demo-chunks"
}

variable "monthly_budget_usd" {
  type        = number
  description = "Monthly account cost budget in USD."
  default     = 20
}

variable "budget_notification_email" {
  type        = string
  description = "Owner email for budget alerts. Set in gitignored terraform.tfvars."
}

provider "aws" {
  region = var.aws_region
}

data "aws_caller_identity" "current" {}
data "aws_partition" "current" {}

# Collection IDs are generated; look up demo-chunks so APIAccessAll stays on that ARN.
data "aws_opensearchserverless_collection" "chunks" {
  name = var.aoss_collection_name
}

locals {
  account_id = data.aws_caller_identity.current.account_id
  partition  = data.aws_partition.current.partition
  region     = var.aws_region

  state_machine_arn = "arn:${local.partition}:states:${local.region}:${local.account_id}:stateMachine:demo-index-emit"
  execution_arn     = "arn:${local.partition}:states:${local.region}:${local.account_id}:execution:demo-index-emit:*"
  lake_bucket_arn   = "arn:${local.partition}:s3:::${var.lake_bucket_name}"
  emit_lambda_arn   = "arn:${local.partition}:lambda:${local.region}:${local.account_id}:function:demo-emit"
  worker_repo_arn   = "arn:${local.partition}:ecr:${local.region}:${local.account_id}:repository:demo-sec-signals-worker"
  pipeline_log_arn  = "arn:${local.partition}:logs:${local.region}:${local.account_id}:log-group:/sec-signals/demo"
  lambda_log_arn    = "arn:${local.partition}:logs:${local.region}:${local.account_id}:log-group:/aws/lambda/demo-emit"

  titan_model_arn = "arn:${local.partition}:bedrock:${local.region}::foundation-model/amazon.titan-embed-text-v2:0"
  haiku_profile_arn = join("", [
    "arn:${local.partition}:bedrock:${local.region}:${local.account_id}:",
    "inference-profile/eu.anthropic.claude-haiku-4-5-20251001-v1:0",
  ])
  # Destinations for eu.anthropic.claude-haiku-4-5-20251001-v1:0 when called from eu-west-1.
  haiku_destination_regions = [
    "eu-central-1",
    "eu-north-1",
    "eu-south-1",
    "eu-south-2",
    "eu-west-1",
    "eu-west-3",
  ]
  haiku_foundation_arns = [
    for dest in local.haiku_destination_regions :
    "arn:${local.partition}:bedrock:${dest}::foundation-model/anthropic.claude-haiku-4-5-20251001-v1:0"
  ]
}

resource "aws_iam_user" "grok_verify" {
  name = "grok-verify"
  tags = {
    Project = "fintech-sec-rag-agent"
    Purpose = "cloud-agent-verify"
  }
}

data "aws_iam_policy_document" "grok_verify" {
  statement {
    sid    = "StartDemoIndexEmit"
    effect = "Allow"
    actions = [
      "states:StartExecution",
    ]
    resources = [local.state_machine_arn]
  }

  statement {
    sid    = "DescribeDemoStateMachine"
    effect = "Allow"
    actions = [
      "states:DescribeStateMachine",
      "states:ListExecutions",
    ]
    resources = [local.state_machine_arn]
  }

  statement {
    sid    = "InspectDemoExecutions"
    effect = "Allow"
    actions = [
      "states:DescribeExecution",
      "states:GetExecutionHistory",
      "states:StopExecution",
    ]
    resources = [local.execution_arn]
  }

  statement {
    sid    = "DescribeDemoLogGroups"
    effect = "Allow"
    actions = [
      "logs:Describe*",
    ]
    resources = ["*"]
  }

  statement {
    sid    = "ReadDemoLogs"
    effect = "Allow"
    actions = [
      "logs:Get*",
      "logs:FilterLogEvents",
      "logs:StartQuery",
      "logs:GetQueryResults",
    ]
    resources = [
      local.pipeline_log_arn,
      "${local.pipeline_log_arn}:*",
      local.lambda_log_arn,
      "${local.lambda_log_arn}:*",
    ]
  }

  statement {
    sid    = "ListLakeBucket"
    effect = "Allow"
    actions = [
      "s3:ListBucket",
    ]
    resources = [local.lake_bucket_arn]
  }

  statement {
    sid    = "ReadLakeObjects"
    effect = "Allow"
    actions = [
      "s3:GetObject",
    ]
    resources = ["${local.lake_bucket_arn}/*"]
  }

  statement {
    sid    = "PutRawEdgarObjects"
    effect = "Allow"
    actions = [
      "s3:PutObject",
    ]
    resources = ["${local.lake_bucket_arn}/raw/edgar/*"]
  }

  statement {
    sid    = "InvokeTitanEmbed"
    effect = "Allow"
    actions = [
      "bedrock:InvokeModel",
    ]
    resources = [local.titan_model_arn]
  }

  statement {
    sid    = "InvokeHaikuEuProfile"
    effect = "Allow"
    actions = [
      "bedrock:InvokeModel",
    ]
    resources = concat([local.haiku_profile_arn], local.haiku_foundation_arns)
  }

  statement {
    sid    = "AossDataPlane"
    effect = "Allow"
    actions = [
      "aoss:APIAccessAll",
    ]
    resources = [data.aws_opensearchserverless_collection.chunks.arn]
  }

  statement {
    sid    = "AossDescribeCollections"
    effect = "Allow"
    actions = [
      "aoss:ListCollections",
      "aoss:BatchGetCollection",
    ]
    resources = ["*"]
  }

  statement {
    sid    = "ReadEmitLambda"
    effect = "Allow"
    actions = [
      "lambda:Get*",
      "lambda:List*",
    ]
    resources = [
      local.emit_lambda_arn,
      "${local.emit_lambda_arn}:*",
    ]
  }

  statement {
    sid    = "ReadWorkerRepository"
    effect = "Allow"
    actions = [
      "ecr:Describe*",
      "ecr:List*",
    ]
    resources = [local.worker_repo_arn]
  }

  statement {
    sid    = "DenyDestructiveAndPrivileged"
    effect = "Deny"
    actions = [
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
    ]
    resources = ["*"]
  }
}

resource "aws_iam_user_policy" "grok_verify" {
  name   = "grok-verify"
  user   = aws_iam_user.grok_verify.name
  policy = data.aws_iam_policy_document.grok_verify.json
}

resource "aws_budgets_budget" "monthly" {
  name         = "fintech-sec-rag-monthly"
  budget_type  = "COST"
  limit_amount = tostring(var.monthly_budget_usd)
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 80
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.budget_notification_email]
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    notification_type          = "FORECASTED"
    subscriber_email_addresses = [var.budget_notification_email]
  }

  tags = {
    Project = "fintech-sec-rag-agent"
  }
}

output "user_arn" {
  value = aws_iam_user.grok_verify.arn
}

output "user_name" {
  value = aws_iam_user.grok_verify.name
}
