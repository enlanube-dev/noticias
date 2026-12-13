variable "name" {
  description = "Prefijo de los recursos del sitio. Debe coincidir con el alcance del rol de deploy y del boundary."
  type        = string
}

variable "bucket_name" {
  description = "Bucket privado con el sitio. Debe calzar con el patrón <marca>-<proyecto>-site-* del bootstrap."
  type        = string
}

variable "domain_name" {
  description = "Dominio público del sitio."
  type        = string
}

variable "certificate_arn" {
  description = "Certificado ACM validado para domain_name, en us-east-1."
  type        = string
}

variable "price_class" {
  description = "Clase de precio de CloudFront. PriceClass_All incluye las ubicaciones de Sudamérica."
  type        = string
  default     = "PriceClass_All"

  validation {
    condition     = contains(["PriceClass_100", "PriceClass_200", "PriceClass_All"], var.price_class)
    error_message = "price_class debe ser PriceClass_100, PriceClass_200 o PriceClass_All."
  }
}

variable "minimum_tls_version" {
  description = "Política TLS mínima entre los visitantes y CloudFront."
  type        = string
  default     = "TLSv1.2_2025"
}

variable "workload_role_path" {
  description = "Path IAM obligatorio para los roles del producto."
  type        = string
}

variable "workload_boundary_arn" {
  description = "Permissions boundary obligatorio para los roles del producto."
  type        = string
}

variable "github_oidc_provider_arn" {
  description = "Proveedor OIDC de GitHub Actions creado por el bootstrap."
  type        = string
}

variable "github_publish_subject" {
  description = "Claim sub (inmutable) que puede asumir el rol de publicación: repositorio y rama."
  type        = string
}

variable "table_arn" {
  description = "Tabla DynamoDB que el workflow de publicación lee para exportar las noticias."
  type        = string
}
