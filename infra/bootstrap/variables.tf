variable "aws_region" {
  description = "Región principal. us-east-1: ACM para CloudFront debe estar aquí y Bedrock tiene mejor disponibilidad."
  type        = string
  default     = "us-east-1"
}

variable "project" {
  description = "Nombre corto del producto. Prefijo de roles, funciones, tablas, etc."
  type        = string
  default     = "noticias"
}

variable "brand" {
  description = "Marca. Prefijo de los buckets S3 (nombres globales)."
  type        = string
  default     = "enlanube"
}

variable "github_org" {
  description = "Organización (o usuario) de GitHub dueña del repo."
  type        = string
  default     = "enlanube-dev"
}

variable "github_repo" {
  description = "Nombre del repositorio en GitHub."
  type        = string
  default     = "noticias"
}

variable "github_deploy_environment" {
  description = "Environment de GitHub autorizado a asumir el rol de deploy."
  type        = string
  default     = "production"
}

variable "create_github_oidc_provider" {
  description = "false si la cuenta ya tiene el proveedor OIDC de GitHub (solo puede existir uno por cuenta)."
  type        = bool
  default     = true
}

variable "state_bucket_name" {
  description = "Bucket del state remoto. Debe coincidir con el bucket de los bloques backend."
  type        = string
  default     = "enlanube-noticias-tfstate"
}

variable "github_default_branch" {
  description = "Rama por defecto del repositorio; el rol de plan confía en sus pushes."
  type        = string
  default     = "master"
}

variable "github_owner_id" {
  description = "ID numérico de la organización en GitHub, parte del claim sub inmutable de OIDC."
  type        = number
  default     = 367448141
}

variable "github_repo_id" {
  description = "ID numérico del repositorio en GitHub, parte del claim sub inmutable de OIDC."
  type        = number
  default     = 1491434222
}
