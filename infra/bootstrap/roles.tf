locals {
  oidc_sub_key = "token.actions.githubusercontent.com:sub"
  oidc_aud_key = "token.actions.githubusercontent.com:aud"

  prod_state_prefix = "prod/"

  arn_prefix = {
    iam     = "arn:${local.partition}:iam::${local.account_id}"
    lambda  = "arn:${local.partition}:lambda:${local.region}:${local.account_id}"
    logs    = "arn:${local.partition}:logs:${local.region}:${local.account_id}"
    ddb     = "arn:${local.partition}:dynamodb:${local.region}:${local.account_id}"
    sqs     = "arn:${local.partition}:sqs:${local.region}:${local.account_id}"
    sns     = "arn:${local.partition}:sns:${local.region}:${local.account_id}"
    sched   = "arn:${local.partition}:scheduler:${local.region}:${local.account_id}"
    cw      = "arn:${local.partition}:cloudwatch:${local.region}:${local.account_id}"
    budgets = "arn:${local.partition}:budgets::${local.account_id}"
  }
}

data "aws_iam_policy_document" "trust_plan" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = [local.github_oidc_provider_arn]
    }

    condition {
      test     = "StringEquals"
      variable = local.oidc_aud_key
      values   = ["sts.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = local.oidc_sub_key
      values = [
        "repo:${local.github_repo_full}:pull_request",
        "repo:${local.github_repo_full}:ref:refs/heads/${var.github_default_branch}",
      ]
    }
  }
}

data "aws_iam_policy_document" "trust_deploy" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = [local.github_oidc_provider_arn]
    }

    condition {
      test     = "StringEquals"
      variable = local.oidc_aud_key
      values   = ["sts.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = local.oidc_sub_key
      values   = ["repo:${local.github_repo_full}:environment:${var.github_deploy_environment}"]
    }
  }
}

resource "aws_iam_role" "gh_plan" {
  name                 = "${local.name}-gh-plan"
  path                 = "/bootstrap/"
  description          = "GitHub Actions: tofu plan del stack prod (PRs y ${var.github_default_branch})."
  assume_role_policy   = data.aws_iam_policy_document.trust_plan.json
  max_session_duration = 3600

  tags = {
    component = "ci-auth"
  }
}

resource "aws_iam_role_policy_attachment" "gh_plan_readonly" {
  role       = aws_iam_role.gh_plan.name
  policy_arn = "arn:${local.partition}:iam::aws:policy/ReadOnlyAccess"
}

data "aws_iam_policy_document" "gh_plan" {
  statement {
    sid       = "StateList"
    actions   = ["s3:ListBucket"]
    resources = [aws_s3_bucket.tfstate.arn]

    condition {
      test     = "StringLike"
      variable = "s3:prefix"
      values   = ["${local.prod_state_prefix}*"]
    }
  }

  statement {
    sid       = "StateRead"
    actions   = ["s3:GetObject"]
    resources = ["${aws_s3_bucket.tfstate.arn}/${local.prod_state_prefix}*"]
  }

  statement {
    sid       = "StateLock"
    actions   = ["s3:PutObject", "s3:DeleteObject"]
    resources = ["${aws_s3_bucket.tfstate.arn}/${local.prod_state_prefix}*.tflock"]
  }

  statement {
    sid    = "DenyDataReads"
    effect = "Deny"
    actions = [
      "dynamodb:BatchGetItem",
      "dynamodb:GetItem",
      "dynamodb:GetRecords",
      "dynamodb:Query",
      "dynamodb:Scan",
      "secretsmanager:GetSecretValue",
      "ssm:GetParameter*",
    ]
    resources = ["*"]
  }

  statement {
    sid           = "DenyObjectReadsOutsideState"
    effect        = "Deny"
    actions       = ["s3:GetObject*"]
    not_resources = ["${aws_s3_bucket.tfstate.arn}/${local.prod_state_prefix}*"]
  }
}

resource "aws_iam_role_policy" "gh_plan" {
  name   = "tofu-plan"
  role   = aws_iam_role.gh_plan.id
  policy = data.aws_iam_policy_document.gh_plan.json
}

resource "aws_iam_role" "gh_deploy" {
  name                 = "${local.name}-gh-deploy"
  path                 = "/bootstrap/"
  description          = "GitHub Actions (environment production): tofu apply del plan aprobado."
  assume_role_policy   = data.aws_iam_policy_document.trust_deploy.json
  max_session_duration = 3600

  tags = {
    component = "ci-auth"
  }
}

data "aws_iam_policy_document" "gh_deploy" {
  statement {
    sid       = "StateList"
    actions   = ["s3:ListBucket"]
    resources = [aws_s3_bucket.tfstate.arn]

    condition {
      test     = "StringLike"
      variable = "s3:prefix"
      values   = ["${local.prod_state_prefix}*"]
    }
  }

  statement {
    sid       = "StateReadWrite"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
    resources = ["${aws_s3_bucket.tfstate.arn}/${local.prod_state_prefix}*"]
  }

  statement {
    sid     = "Lambda"
    actions = ["lambda:*"]
    resources = [
      "${local.arn_prefix.lambda}:function:${local.name}-*",
      "${local.arn_prefix.lambda}:event-source-mapping:*",
    ]
  }

  statement {
    sid       = "LambdaCreateEventSourceMapping"
    actions   = ["lambda:CreateEventSourceMapping"]
    resources = ["*"]

    condition {
      test     = "ArnLike"
      variable = "lambda:FunctionArn"
      values   = ["${local.arn_prefix.lambda}:function:${local.name}-*"]
    }
  }

  statement {
    sid = "LambdaRead"
    actions = [
      "lambda:GetAccountSettings",
      "lambda:ListEventSourceMappings",
      "lambda:ListFunctions",
    ]
    resources = ["*"]
  }

  statement {
    sid     = "DynamoDB"
    actions = ["dynamodb:*"]
    resources = [
      "${local.arn_prefix.ddb}:table/${local.name}",
      "${local.arn_prefix.ddb}:table/${local.name}/*",
    ]
  }

  statement {
    sid       = "DynamoDBRead"
    actions   = ["dynamodb:DescribeLimits", "dynamodb:ListTables"]
    resources = ["*"]
  }

  statement {
    sid     = "Scheduler"
    actions = ["scheduler:*"]
    resources = [
      "${local.arn_prefix.sched}:schedule/*/${local.name}-*",
      "${local.arn_prefix.sched}:schedule-group/${local.name}*",
    ]
  }

  statement {
    sid     = "SqsSns"
    actions = ["sqs:*", "sns:*"]
    resources = [
      "${local.arn_prefix.sqs}:${local.name}-*",
      "${local.arn_prefix.sns}:${local.name}-*",
    ]
  }

  statement {
    sid     = "Logs"
    actions = ["logs:*"]
    resources = [
      "${local.arn_prefix.logs}:log-group:/aws/lambda/${local.name}-*",
      "${local.arn_prefix.logs}:log-group:/aws/lambda/${local.name}-*:*",
    ]
  }

  statement {
    sid       = "LogsRead"
    actions   = ["logs:DescribeLogGroups"]
    resources = ["*"]
  }

  statement {
    sid = "Alarms"
    actions = [
      "cloudwatch:DeleteAlarms",
      "cloudwatch:DescribeAlarms",
      "cloudwatch:ListTagsForResource",
      "cloudwatch:PutMetricAlarm",
      "cloudwatch:TagResource",
      "cloudwatch:UntagResource",
    ]
    resources = ["${local.arn_prefix.cw}:alarm:${local.name}-*"]
  }

  statement {
    sid       = "AlarmsRead"
    actions   = ["cloudwatch:DescribeAlarms"]
    resources = ["*"]
  }

  statement {
    sid       = "Budgets"
    actions   = ["budgets:*"]
    resources = ["${local.arn_prefix.budgets}:budget/${local.name}-*"]
  }

  statement {
    sid       = "BedrockRead"
    actions   = ["bedrock:Get*", "bedrock:List*"]
    resources = ["*"]
  }

  statement {
    sid     = "SiteBuckets"
    actions = ["s3:*"]
    resources = [
      "arn:${local.partition}:s3:::${local.bucket_prefix}-site-*",
      "arn:${local.partition}:s3:::${local.bucket_prefix}-site-*/*",
    ]
  }

  statement {
    sid       = "CloudFront"
    actions   = ["cloudfront:*"]
    resources = ["*"]
  }

  statement {
    sid = "Certificates"
    actions = [
      "acm:AddTagsToCertificate",
      "acm:DeleteCertificate",
      "acm:DescribeCertificate",
      "acm:GetCertificate",
      "acm:ListCertificates",
      "acm:ListTagsForCertificate",
      "acm:RemoveTagsFromCertificate",
      "acm:RequestCertificate",
    ]
    resources = ["*"]
  }

  statement {
    sid = "IamRolesWithBoundary"
    actions = [
      "iam:AttachRolePolicy",
      "iam:CreateRole",
      "iam:PutRolePermissionsBoundary",
      "iam:PutRolePolicy",
    ]
    resources = ["${local.arn_prefix.iam}:role${local.workload_role_path}*"]

    condition {
      test     = "StringEquals"
      variable = "iam:PermissionsBoundary"
      values   = [aws_iam_policy.workload_boundary.arn]
    }
  }

  statement {
    sid = "IamRolesManage"
    actions = [
      "iam:DeleteRole",
      "iam:DeleteRolePolicy",
      "iam:DetachRolePolicy",
      "iam:GetRole",
      "iam:GetRolePolicy",
      "iam:ListAttachedRolePolicies",
      "iam:ListInstanceProfilesForRole",
      "iam:ListRolePolicies",
      "iam:ListRoleTags",
      "iam:TagRole",
      "iam:UntagRole",
      "iam:UpdateAssumeRolePolicy",
      "iam:UpdateRole",
      "iam:UpdateRoleDescription",
    ]
    resources = ["${local.arn_prefix.iam}:role${local.workload_role_path}*"]
  }

  statement {
    sid       = "IamPassRole"
    actions   = ["iam:PassRole"]
    resources = ["${local.arn_prefix.iam}:role${local.workload_role_path}*"]

    condition {
      test     = "StringEquals"
      variable = "iam:PassedToService"
      values   = ["lambda.amazonaws.com", "scheduler.amazonaws.com"]
    }
  }

  statement {
    sid = "IamRead"
    actions = [
      "iam:GetOpenIDConnectProvider",
      "iam:GetPolicy",
      "iam:GetPolicyVersion",
    ]
    resources = [
      local.github_oidc_provider_arn,
      aws_iam_policy.workload_boundary.arn,
      "arn:${local.partition}:iam::aws:policy/*",
    ]
  }

  statement {
    sid    = "DenyBoundaryTampering"
    effect = "Deny"
    actions = [
      "iam:CreatePolicyVersion",
      "iam:DeletePolicy",
      "iam:DeletePolicyVersion",
      "iam:SetDefaultPolicyVersion",
    ]
    resources = [aws_iam_policy.workload_boundary.arn]
  }

  statement {
    sid       = "DenyBoundaryRemoval"
    effect    = "Deny"
    actions   = ["iam:DeleteRolePermissionsBoundary"]
    resources = ["*"]
  }

  statement {
    sid       = "DenyBootstrapRoles"
    effect    = "Deny"
    actions   = ["iam:*"]
    resources = ["${local.arn_prefix.iam}:role/bootstrap/*"]
  }

  statement {
    sid       = "DenyBootstrapState"
    effect    = "Deny"
    actions   = ["s3:*"]
    resources = ["${aws_s3_bucket.tfstate.arn}/bootstrap/*"]
  }
}

resource "aws_iam_role_policy" "gh_deploy" {
  name   = "tofu-deploy"
  role   = aws_iam_role.gh_deploy.id
  policy = data.aws_iam_policy_document.gh_deploy.json
}
