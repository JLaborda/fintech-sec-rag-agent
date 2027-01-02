terraform {
  required_version = ">= 1.5.0"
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

variable "state_bucket_name" {
  type    = string
  default = "fintech-sec-rag-tfstate-084032333730"
}

variable "lake_bucket_name" {
  type    = string
  default = "demo-sec-signals-lake"
}

provider "aws" {
  region = var.aws_region
}

data "aws_caller_identity" "current" {}
data "aws_partition" "current" {}

resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
  tags = {
    Project = "fintech-sec-rag-agent"
  }
}

locals {
  # This repository was created before 2026-07-15 (legacy sub). Trust both
  # formats so an opt-in to immutable subject claims does not break deploy.
  github_subjects = [
    "repo:JLaborda/fintech-sec-rag-agent:ref:refs/heads/develop",
    "repo:JLaborda/fintech-sec-rag-agent:ref:refs/heads/main",
    "repo:JLaborda@15078416/fintech-sec-rag-agent@1448252236:ref:refs/heads/develop",
    "repo:JLaborda@15078416/fintech-sec-rag-agent@1448252236:ref:refs/heads/main",
  ]
  account_id = data.aws_caller_identity.current.account_id
  partition  = data.aws_partition.current.partition
}

data "aws_iam_policy_document" "github_assume" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:sub"
      values   = local.github_subjects
    }
  }
}

resource "aws_iam_role" "deploy" {
  name               = "fintech-sec-rag-github-deploy"
  assume_role_policy = data.aws_iam_policy_document.github_assume.json
  tags = {
    Project = "fintech-sec-rag-agent"
  }
}

data "aws_iam_policy_document" "deploy" {
  statement {
    sid    = "TerraformState"
    effect = "Allow"
    actions = [
      "s3:ListBucket",
      "s3:GetObject",
      "s3:PutObject",
      "s3:DeleteObject",
    ]
    resources = [
      "arn:${local.partition}:s3:::${var.state_bucket_name}",
      "arn:${local.partition}:s3:::${var.state_bucket_name}/*",
    ]
  }

  statement {
    sid    = "DemoLake"
    effect = "Allow"
    actions = [
      "s3:*",
    ]
    resources = [
      "arn:${local.partition}:s3:::${var.lake_bucket_name}",
      "arn:${local.partition}:s3:::${var.lake_bucket_name}/*",
    ]
  }

  statement {
    sid    = "DemoIamRoles"
    effect = "Allow"
    actions = [
      "iam:CreateRole",
      "iam:DeleteRole",
      "iam:GetRole",
      "iam:UpdateRole",
      "iam:TagRole",
      "iam:UntagRole",
      "iam:ListRoleTags",
      "iam:PassRole",
      "iam:PutRolePolicy",
      "iam:GetRolePolicy",
      "iam:DeleteRolePolicy",
      "iam:ListRolePolicies",
      "iam:AttachRolePolicy",
      "iam:DetachRolePolicy",
      "iam:ListAttachedRolePolicies",
      "iam:ListInstanceProfilesForRole",
    ]
    resources = [
      "arn:${local.partition}:iam::${local.account_id}:role/demo-*",
    ]
  }

  statement {
    sid    = "IamReadForRefresh"
    effect = "Allow"
    actions = [
      "iam:GetPolicy",
      "iam:GetPolicyVersion",
      "iam:ListPolicies",
    ]
    resources = ["*"]
  }

  statement {
    sid    = "DemoStackServices"
    effect = "Allow"
    actions = [
      "aoss:*",
      "ecr:*",
      "ecs:*",
      "lambda:*",
      "states:*",
      "events:*",
      "logs:*",
      "glue:*",
      "athena:*",
      "ssm:*",
      "apigateway:*",
    ]
    resources = ["*"]
  }

  statement {
    sid    = "ReadNetworkingAndIdentity"
    effect = "Allow"
    actions = [
      "ec2:DescribeVpcs",
      "ec2:DescribeVpcAttribute",
      "ec2:DescribeSubnets",
      "ec2:DescribeAvailabilityZones",
      "ec2:DescribeSecurityGroups",
      "sts:GetCallerIdentity",
      "kms:Decrypt",
      "kms:Encrypt",
      "kms:GenerateDataKey",
      "kms:DescribeKey",
    ]
    resources = ["*"]
  }
}

resource "aws_iam_role_policy" "deploy" {
  name   = "fintech-sec-rag-github-deploy"
  role   = aws_iam_role.deploy.id
  policy = data.aws_iam_policy_document.deploy.json
}

output "deploy_role_arn" {
  value = aws_iam_role.deploy.arn
}

output "oidc_provider_arn" {
  value = aws_iam_openid_connect_provider.github.arn
}
