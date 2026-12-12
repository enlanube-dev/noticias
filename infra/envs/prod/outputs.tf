output "workload_role_path" {
  description = "Path IAM obligatorio para los roles del producto."
  value       = local.workload_role_path
}

output "workload_boundary_arn" {
  description = "Permissions boundary obligatorio (creado por infra/bootstrap)."
  value       = local.workload_boundary_arn
}
