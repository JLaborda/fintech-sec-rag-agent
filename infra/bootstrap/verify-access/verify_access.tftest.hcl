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
}

run "rendered_policy_scopes_aoss_by_collection_name" {
  command = apply

  variables {
    budget_notification_email = "owner@example.com"
  }

  assert {
    condition = anytrue([
      for statement in jsondecode(aws_iam_user_policy.grok_verify.policy).Statement :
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
}
