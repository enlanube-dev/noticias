locals {
  site_domain = "${var.site_subdomain}.${var.zone_name}"
  github_sub  = "repo:${var.github_org}@${var.github_owner_id}/${var.github_repo}@${var.github_repo_id}"
}

module "site" {
  source = "../../modules/site"

  name                     = local.name
  bucket_name              = "${var.brand}-${var.project}-site-prod"
  domain_name              = local.site_domain
  certificate_arn          = aws_acm_certificate_validation.site.certificate_arn
  workload_role_path       = local.workload_role_path
  workload_boundary_arn    = local.workload_boundary_arn
  github_oidc_provider_arn = "arn:${local.partition}:iam::${local.account_id}:oidc-provider/token.actions.githubusercontent.com"
  github_publish_subject   = "${local.github_sub}:ref:refs/heads/${var.github_default_branch}"
  table_arn                = module.pipeline.table_arn
}
