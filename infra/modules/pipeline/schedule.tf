resource "aws_scheduler_schedule" "ingest" {
  name                = local.ingest_name
  description         = "Ingesta de feeds."
  schedule_expression = var.ingest_schedule
  state               = "ENABLED"

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = aws_lambda_function.ingest.arn
    role_arn = aws_iam_role.scheduler.arn

    retry_policy {
      maximum_retry_attempts       = 2
      maximum_event_age_in_seconds = 3600
    }
  }
}

resource "aws_scheduler_schedule" "sweep" {
  name                = "${local.summarize_name}-sweep"
  description         = "Barrido de noticias que quedaron pendientes de resumen."
  schedule_expression = var.sweep_schedule
  state               = var.summarize_enabled ? "ENABLED" : "DISABLED"

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = aws_lambda_function.summarize.arn
    role_arn = aws_iam_role.scheduler.arn
    input    = jsonencode({ action = "sweep" })

    retry_policy {
      maximum_retry_attempts       = 0
      maximum_event_age_in_seconds = 3600
    }
  }
}
