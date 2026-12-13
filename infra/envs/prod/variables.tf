variable "aws_region" {
  description = "Región principal."
  type        = string
  default     = "us-east-1"
}

variable "project" {
  description = "Nombre corto del producto. Debe coincidir con infra/bootstrap."
  type        = string
  default     = "noticias"
}

variable "brand" {
  description = "Marca. Prefijo de buckets S3. Debe coincidir con infra/bootstrap."
  type        = string
  default     = "enlanube"
}

variable "github_org" {
  description = "Organización de GitHub dueña del repo."
  type        = string
  default     = "enlanube-dev"
}

variable "github_repo" {
  description = "Nombre del repositorio."
  type        = string
  default     = "noticias"
}

variable "alert_email" {
  description = "Email de alarmas y alertas de presupuesto. En CI viene del secret ALERT_EMAIL (TF_VAR_alert_email)."
  type        = string
  sensitive   = true

  validation {
    condition     = can(regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$", var.alert_email))
    error_message = "alert_email debe ser un email válido (secret ALERT_EMAIL en GitHub)."
  }
}

variable "summarize_enabled" {
  description = "Activa el stream hacia la Lambda de resumen y el barrido diario. Requiere la API key del proveedor en SSM."
  type        = bool
  default     = true
}
