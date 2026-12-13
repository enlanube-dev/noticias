locals {
  placeholder_handler = "def handler(event, context):\n    return {\"placeholder\": True}\n"
}

data "archive_file" "placeholder" {
  type        = "zip"
  output_path = "${var.placeholder_dir}/${var.name}-placeholder.zip"

  source {
    filename = "noticias/__init__.py"
    content  = ""
  }

  source {
    filename = "noticias/handlers/__init__.py"
    content  = ""
  }

  source {
    filename = "noticias/handlers/ingest.py"
    content  = local.placeholder_handler
  }

  source {
    filename = "noticias/handlers/summarize.py"
    content  = local.placeholder_handler
  }
}

resource "aws_cloudwatch_log_group" "ingest" {
  name              = "/aws/lambda/${local.ingest_name}"
  retention_in_days = var.log_retention_days

  tags = {
    component = "pipeline"
  }
}

resource "aws_cloudwatch_log_group" "summarize" {
  name              = "/aws/lambda/${local.summarize_name}"
  retention_in_days = var.log_retention_days

  tags = {
    component = "pipeline"
  }
}

resource "aws_lambda_function" "ingest" {
  function_name = local.ingest_name
  description   = "Lee los feeds de config/sources.yaml y guarda las noticias nuevas."
  role          = aws_iam_role.ingest.arn
  runtime       = var.lambda_runtime
  architectures = ["arm64"]
  handler       = "noticias.handlers.ingest.handler"
  memory_size   = 256
  timeout       = 120
  filename      = data.archive_file.placeholder.output_path

  environment {
    variables = {
      TABLE_NAME         = aws_dynamodb_table.news.name
      MAX_AGE_DAYS       = tostring(var.max_age_days)
      MAX_NEW_PER_SOURCE = tostring(var.max_new_per_source)
    }
  }

  logging_config {
    log_format            = "JSON"
    log_group             = aws_cloudwatch_log_group.ingest.name
    application_log_level = "INFO"
    system_log_level      = "WARN"
  }

  tags = {
    component = "pipeline"
  }

  lifecycle {
    ignore_changes = [filename, source_code_hash]
  }

  depends_on = [aws_iam_role_policy.ingest]
}

resource "aws_lambda_function_event_invoke_config" "ingest" {
  function_name                = aws_lambda_function.ingest.function_name
  maximum_retry_attempts       = 0
  maximum_event_age_in_seconds = 3600
}

resource "aws_lambda_function" "summarize" {
  function_name = local.summarize_name
  description   = "Resume en español las noticias nuevas con Claude y verifica su fidelidad."
  role          = aws_iam_role.summarize.arn
  runtime       = var.lambda_runtime
  architectures = ["arm64"]
  handler       = "noticias.handlers.summarize.handler"
  memory_size   = 256
  timeout       = 900
  filename      = data.archive_file.placeholder.output_path

  environment {
    variables = {
      TABLE_NAME                   = aws_dynamodb_table.news.name
      LLM_PROVIDER                 = var.llm_provider
      LLM_MODEL_ID                 = var.llm_model_id
      OPENROUTER_API_KEY_PARAMETER = var.openrouter_api_key_parameter
    }
  }

  logging_config {
    log_format            = "JSON"
    log_group             = aws_cloudwatch_log_group.summarize.name
    application_log_level = "INFO"
    system_log_level      = "WARN"
  }

  tags = {
    component = "pipeline"
  }

  lifecycle {
    ignore_changes = [filename, source_code_hash]
  }

  depends_on = [aws_iam_role_policy.summarize]
}

resource "aws_lambda_function_event_invoke_config" "summarize" {
  function_name                = aws_lambda_function.summarize.function_name
  maximum_retry_attempts       = 0
  maximum_event_age_in_seconds = 3600
}
