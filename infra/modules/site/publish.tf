data "aws_iam_policy_document" "publish_trust" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = [var.github_oidc_provider_arn]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:sub"
      values   = [var.github_publish_subject]
    }
  }
}

resource "aws_iam_role" "publish" {
  name                 = local.publish_role_name
  path                 = var.workload_role_path
  description          = "GitHub Actions: exporta las noticias, construye el sitio y lo publica en ${var.domain_name}."
  assume_role_policy   = data.aws_iam_policy_document.publish_trust.json
  permissions_boundary = var.workload_boundary_arn
  max_session_duration = 3600

  tags = {
    component = "ci-auth"
  }
}

data "aws_iam_policy_document" "publish" {
  statement {
    sid       = "NewsRead"
    actions   = ["dynamodb:GetItem", "dynamodb:Query"]
    resources = [var.table_arn, "${var.table_arn}/index/by_date"]
  }

  statement {
    sid       = "SiteList"
    actions   = ["s3:ListBucket"]
    resources = [aws_s3_bucket.site.arn]
  }

  statement {
    sid       = "SiteWrite"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
    resources = ["${aws_s3_bucket.site.arn}/*"]
  }

  statement {
    sid       = "Invalidate"
    actions   = ["cloudfront:CreateInvalidation", "cloudfront:GetInvalidation"]
    resources = [aws_cloudfront_distribution.site.arn]
  }
}

resource "aws_iam_role_policy" "publish" {
  name   = "publish-site"
  role   = aws_iam_role.publish.id
  policy = data.aws_iam_policy_document.publish.json
}
