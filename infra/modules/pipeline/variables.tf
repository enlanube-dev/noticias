variable "name" {
  description = "Prefijo de los recursos del pipeline. Debe coincidir con el alcance del rol de deploy y del boundary."
  type        = string
}

variable "workload_role_path" {
  description = "Path IAM obligatorio para los roles del producto."
  type        = string
}

variable "workload_boundary_arn" {
  description = "Permissions boundary obligatorio para los roles del producto."
  type        = string
}

variable "placeholder_dir" {
  description = "Directorio donde se genera el zip inicial de las Lambdas. El código real lo publica el workflow deploy-pipeline."
  type        = string
}

variable "lambda_runtime" {
  description = "Runtime de las Lambdas. Debe coincidir con requires-python del pipeline."
  type        = string
  default     = "python3.15"
}

variable "llm_provider" {
  description = "Proveedor del modelo de resumen: openrouter o bedrock."
  type        = string
  default     = "openrouter"

  validation {
    condition     = contains(["openrouter", "bedrock"], var.llm_provider)
    error_message = "llm_provider debe ser openrouter o bedrock."
  }
}

variable "llm_model_id" {
  description = "ID del modelo en el proveedor elegido. Vacío usa el default del pipeline (Claude Haiku 5.5)."
  type        = string
  default     = ""
}

variable "openrouter_api_key_parameter" {
  description = "Parámetro SecureString de SSM con la API key de OpenRouter. Se crea a mano, fuera de OpenTofu."
  type        = string
  default     = "/noticias/openrouter-api-key"
}

variable "summarize_enabled" {
  description = "Activa el stream hacia la Lambda de resumen y el barrido diario de pendientes."
  type        = bool
  default     = false
}

variable "ingest_schedule" {
  description = "Frecuencia de la ingesta."
  type        = string
  default     = "rate(1 hour)"
}

variable "sweep_schedule" {
  description = "Frecuencia del barrido de noticias que quedaron pendientes."
  type        = string
  default     = "cron(30 6 * * ? *)"
}

variable "max_age_days" {
  description = "Antigüedad máxima, en días, de las noticias que se ingestan."
  type        = number
  default     = 7
}

variable "max_new_per_source" {
  description = "Máximo de noticias nuevas que la ingesta guarda por fuente en cada ejecución."
  type        = number
  default     = 50

  validation {
    condition     = var.max_new_per_source >= 1 && var.max_new_per_source == floor(var.max_new_per_source)
    error_message = "max_new_per_source tiene que ser un entero mayor o igual a 1."
  }
}

variable "log_retention_days" {
  description = "Retención de los logs de las Lambdas."
  type        = number
  default     = 14
}

variable "alert_email" {
  description = "Email que recibe las alarmas y las alertas de presupuesto."
  type        = string
  sensitive   = true
}

variable "monthly_budget_usd" {
  description = "Presupuesto mensual de la cuenta, en USD."
  type        = number
  default     = 5
}

variable "budget_alert_thresholds" {
  description = "Porcentajes del presupuesto que disparan una alerta por gasto real."
  type        = list(number)
  default     = [60, 100]
}
