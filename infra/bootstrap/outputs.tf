output "account_id" {
  value = local.account_id
}

output "state_bucket" {
  value = aws_s3_bucket.tfstate.id
}

output "github_oidc_provider_arn" {
  value = local.github_oidc_provider_arn
}

output "workload_boundary_arn" {
  description = "Permissions boundary obligatorio para los roles bajo /noticias/."
  value       = aws_iam_policy.workload_boundary.arn
}

output "gh_plan_role_arn" {
  description = "Secret/variable de GitHub: AWS_PLAN_ROLE_ARN."
  value       = aws_iam_role.gh_plan.arn
}

output "gh_deploy_role_arn" {
  description = "Variable del environment 'production' en GitHub: AWS_DEPLOY_ROLE_ARN."
  value       = aws_iam_role.gh_deploy.arn
}
