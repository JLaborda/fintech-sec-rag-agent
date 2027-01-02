mock_provider "aws" {
  mock_data "aws_caller_identity" {
    defaults = {
      account_id = "123456789012"
      arn        = "arn:aws:iam::123456789012:root"
      user_id    = "123456789012"
    }
  }

  mock_data "aws_partition" {
    defaults = {
      partition          = "aws"
      dns_suffix         = "amazonaws.com"
      reverse_dns_prefix = "com.amazonaws"
    }
  }

  mock_resource "aws_iam_policy" {
    defaults = {
      arn = "arn:aws:iam::123456789012:policy/grok-verify"
    }
  }
}

run "rendered_policy_scopes_aoss_by_collection_name" {
  command = apply

  variables {
    budget_notification_email = "owner@example.com"
  }

  assert {
    condition = anytrue([
      for statement in jsondecode(aws_iam_policy.grok_verify.policy).Statement :
      statement.Sid == "AossDataPlane" &&
      contains(statement.Action, "aoss:APIAccessAll") &&
      contains(
        statement.Resource,
        "arn:aws:aoss:eu-west-1:123456789012:collection/*",
      ) &&
      try(statement.Condition.StringEquals["aoss:collection"], "") == "demo-chunks"
    ])
    error_message = "APIAccessAll must target collection/* and StringEquals aoss:collection=demo-chunks."
  }

  assert {
    condition     = aws_iam_user.grok_verify.name == "grok-verify"
    error_message = "Verify IAM user name must stay grok-verify."
  }

  assert {
    condition     = aws_iam_policy.grok_verify.name == "grok-verify"
    error_message = "Managed policy name must stay grok-verify."
  }

  assert {
    condition = (
      aws_iam_user_policy_attachment.grok_verify.user == "grok-verify" &&
      aws_iam_user_policy_attachment.grok_verify.policy_arn == aws_iam_policy.grok_verify.arn
    )
    error_message = "grok-verify must attach the managed policy."
  }

  assert {
    # jsonencode is already compact; length() is character count and matches bytes for this ASCII document.
    condition     = length(jsonencode(jsondecode(aws_iam_policy.grok_verify.policy))) < 6144
    error_message = "Managed policy JSON must stay under the 6144-byte IAM limit."
  }
}
