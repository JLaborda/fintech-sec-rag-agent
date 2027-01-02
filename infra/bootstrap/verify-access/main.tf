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

  # Collection IDs change on every demo recreate; name-scope APIAccessAll instead.
  aoss_collection_arn = "arn:${local.partition}:aoss:${local.region}:${local.account_id}:collection/*"
}

resource "aws_iam_user" "grok_verify" {
  name = "grok-verify"
  tags = {
    Project = "fintech-sec-rag-agent"
    Purpose = "cloud-agent-verify"
  }
}

# jsonencode keeps the rendered policy inspectable under terraform test mock_provider.
# aws_iam_policy_document.json is a computed attribute and is mocked as a random string.
locals {
  grok_verify_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "StartDemoIndexEmit"
        Effect   = "Allow"
        Action   = ["states:StartExecution"]
        Resource = [local.state_machine_arn]
      },
      {
        Sid    = "DescribeDemoStateMachine"
        Effect = "Allow"
        Action = [
          "states:DescribeStateMachine",
          "states:ListExecutions",
        ]
        Resource = [local.state_machine_arn]
      },
      {
        Sid    = "InspectDemoExecutions"
        Effect = "Allow"
        Action = [
          "states:DescribeExecution",
          "states:GetExecutionHistory",
          "states:StopExecution",
        ]
        Resource = [local.execution_arn]
      },
      {
        Sid      = "DescribeDemoLogGroups"
        Effect   = "Allow"
        Action   = ["logs:Describe*"]
        Resource = ["*"]
      },
      {
        Sid    = "ReadDemoLogs"
        Effect = "Allow"
        Action = [
          "logs:Get*",
          "logs:FilterLogEvents",
          "logs:StartQuery",
          "logs:GetQueryResults",
        ]
        Resource = [
          local.pipeline_log_arn,
          "${local.pipeline_log_arn}:*",
          local.lambda_log_arn,
          "${local.lambda_log_arn}:*",
        ]
      },
      {
        Sid      = "ListLakeBucket"
        Effect   = "Allow"
        Action   = ["s3:ListBucket"]
        Resource = [local.lake_bucket_arn]
      },
      {
        Sid      = "ReadLakeObjects"
        Effect   = "Allow"
        Action   = ["s3:GetObject"]
        Resource = ["${local.lake_bucket_arn}/*"]
      },
      {
        Sid      = "PutRawEdgarObjects"
        Effect   = "Allow"
        Action   = ["s3:PutObject"]
        Resource = ["${local.lake_bucket_arn}/raw/edgar/*"]
      },
      {
        Sid      = "InvokeTitanEmbed"
        Effect   = "Allow"
        Action   = ["bedrock:InvokeModel"]
        Resource = [local.titan_model_arn]
      },
      {
        Sid      = "InvokeHaikuEuProfile"
        Effect   = "Allow"
        Action   = ["bedrock:InvokeModel"]
        Resource = concat([local.haiku_profile_arn], local.haiku_foundation_arns)
      },
      {
        Sid      = "AossDataPlane"
        Effect   = "Allow"
        Action   = ["aoss:APIAccessAll"]
        Resource = [local.aoss_collection_arn]
        Condition = {
          StringEquals = {
            "aoss:collection" = var.aoss_collection_name
          }
        }
      },
      {
        Sid    = "AossDescribeCollections"
        Effect = "Allow"
        Action = [
          "aoss:ListCollections",
          "aoss:BatchGetCollection",
        ]
        Resource = ["*"]
      },
      {
        Sid    = "ReadEmitLambda"
        Effect = "Allow"
        Action = [
          "lambda:Get*",
          "lambda:List*",
        ]
        Resource = [
          local.emit_lambda_arn,
          "${local.emit_lambda_arn}:*",
        ]
      },
      {
        Sid    = "ReadWorkerRepository"
        Effect = "Allow"
        Action = [
          "ecr:Describe*",
          "ecr:List*",
        ]
        Resource = [local.worker_repo_arn]
      },
      {
        Sid    = "DenyDestructiveAndPrivileged"
        Effect = "Deny"
        Action = [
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
        Resource = ["*"]
      },
    ]
  })
}

# Inline user policies are capped at 2048 bytes. A managed policy allows 6144.
resource "aws_iam_policy" "grok_verify" {
  name   = "grok-verify"
  policy = local.grok_verify_policy
}

resource "aws_iam_user_policy_attachment" "grok_verify" {
  user       = aws_iam_user.grok_verify.name
  policy_arn = aws_iam_policy.grok_verify.arn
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
