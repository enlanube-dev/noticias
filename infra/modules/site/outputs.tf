output "bucket_name" {
  description = "Bucket privado con el sitio."
  value       = aws_s3_bucket.site.bucket
}

output "distribution_id" {
  description = "ID de la distribución de CloudFront."
  value       = aws_cloudfront_distribution.site.id
}

output "distribution_domain_name" {
  description = "Dominio *.cloudfront.net al que apunta el CNAME del sitio."
  value       = aws_cloudfront_distribution.site.domain_name
}

output "publish_role_arn" {
  description = "Rol que asume el workflow publish-site."
  value       = aws_iam_role.publish.arn
}
