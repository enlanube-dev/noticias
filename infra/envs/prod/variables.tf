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
