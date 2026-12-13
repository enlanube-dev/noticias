output "workload_role_path" {
  description = "Path IAM obligatorio para los roles del producto."
  value       = local.workload_role_path
}

output "workload_boundary_arn" {
  description = "Permissions boundary obligatorio (creado por infra/bootstrap)."
  value       = local.workload_boundary_arn
}

output "table_name" {
  description = "Tabla DynamoDB de noticias."
  value       = module.pipeline.table_name
}

output "function_names" {
  description = "Lambdas del pipeline."
  value       = module.pipeline.function_names
}

output "summarize_dlq_url" {
  description = "Cola con los registros que agotaron los reintentos de resumen."
  value       = module.pipeline.summarize_dlq_url
}

output "site_url" {
  description = "URL pública del sitio."
  value       = "https://${local.site_domain}/"
}

output "site_bucket" {
  description = "Bucket privado con el sitio."
  value       = module.site.bucket_name
}

output "site_distribution_id" {
  description = "ID de la distribución de CloudFront."
  value       = module.site.distribution_id
}

output "publish_role_arn" {
  description = "Rol de publish-site. Va en el secret AWS_PUBLISH_ROLE_ARN."
  value       = module.site.publish_role_arn
}
