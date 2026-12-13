data "aws_iam_policy_document" "lambda_trust" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [local.account_id]
    }
  }
}

data "aws_iam_policy_document" "ingest" {
  statement {
    sid       = "Logs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.ingest.arn}:*"]
  }

  statement {
    sid       = "Table"
    actions   = ["dynamodb:GetItem", "dynamodb:PutItem"]
    resources = [aws_dynamodb_table.news.arn]
  }
}

data "aws_iam_policy_document" "summarize" {
  statement {
    sid       = "Logs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.summarize.arn}:*"]
  }

  statement {
    sid       = "Table"
    actions   = ["dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:Scan", "dynamodb:UpdateItem"]
    resources = [aws_dynamodb_table.news.arn]
  }

  statement {
    sid = "Stream"
    actions = [
      "dynamodb:DescribeStream",
      "dynamodb:GetRecords",
      "dynamodb:GetShardIterator",
      "dynamodb:ListStreams",
    ]
    resources = [aws_dynamodb_table.news.stream_arn]
  }

  statement {
    sid       = "DeadLetters"
    actions   = ["sqs:SendMessage"]
    resources = [aws_sqs_queue.summarize_dlq.arn]
  }

  dynamic "statement" {
    for_each = local.uses_openrouter ? [] : [true]

    content {
      sid       = "Bedrock"
      actions   = ["bedrock-mantle:CreateInference"]
      resources = ["*"]
    }
  }

  dynamic "statement" {
    for_each = local.uses_openrouter ? [true] : []

    content {
      sid       = "OpenRouterKey"
      actions   = ["ssm:GetParameter"]
      resources = [local.openrouter_parameter_arn]
    }
  }

  dynamic "statement" {
    for_each = local.uses_openrouter ? [true] : []

    content {
      sid       = "OpenRouterKeyDecrypt"
      actions   = ["kms:Decrypt"]
      resources = ["*"]

      condition {
        test     = "StringEquals"
        variable = "kms:ViaService"
        values   = ["ssm.${local.region}.amazonaws.com"]
      }
    }
  }
}

resource "aws_iam_role" "ingest" {
  name                 = local.ingest_name
  path                 = var.workload_role_path
  description          = "Lambda de ingesta de feeds."
  assume_role_policy   = data.aws_iam_policy_document.lambda_trust.json
  permissions_boundary = var.workload_boundary_arn

  tags = {
    component = "pipeline"
  }
}

resource "aws_iam_role_policy" "ingest" {
  name   = "ingest"
  role   = aws_iam_role.ingest.id
  policy = data.aws_iam_policy_document.ingest.json
}

resource "aws_iam_role" "summarize" {
  name                 = local.summarize_name
  path                 = var.workload_role_path
  description          = "Lambda de resumen con Claude."
  assume_role_policy   = data.aws_iam_policy_document.lambda_trust.json
  permissions_boundary = var.workload_boundary_arn

  tags = {
    component = "pipeline"
  }
}

resource "aws_iam_role_policy" "summarize" {
  name   = "summarize"
  role   = aws_iam_role.summarize.id
  policy = data.aws_iam_policy_document.summarize.json
}

data "aws_iam_policy_document" "scheduler_trust" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["scheduler.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [local.account_id]
    }
  }
}

data "aws_iam_policy_document" "scheduler" {
  statement {
    sid     = "InvokePipeline"
    actions = ["lambda:InvokeFunction"]
    resources = [
      aws_lambda_function.ingest.arn,
      aws_lambda_function.summarize.arn,
    ]
  }
}

resource "aws_iam_role" "scheduler" {
  name                 = "${var.name}-scheduler"
  path                 = var.workload_role_path
  description          = "EventBridge Scheduler: invoca las Lambdas del pipeline."
  assume_role_policy   = data.aws_iam_policy_document.scheduler_trust.json
  permissions_boundary = var.workload_boundary_arn

  tags = {
    component = "pipeline"
  }
}

resource "aws_iam_role_policy" "scheduler" {
  name   = "invoke-pipeline"
  role   = aws_iam_role.scheduler.id
  policy = data.aws_iam_policy_document.scheduler.json
}
