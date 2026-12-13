resource "aws_sqs_queue" "summarize_dlq" {
  name                      = "${local.summarize_name}-dlq"
  message_retention_seconds = 1209600
  sqs_managed_sse_enabled   = true

  tags = {
    component  = "pipeline"
    visibility = "private"
  }
}

resource "aws_lambda_event_source_mapping" "summarize" {
  function_name                      = aws_lambda_function.summarize.arn
  event_source_arn                   = aws_dynamodb_table.news.stream_arn
  enabled                            = var.summarize_enabled
  starting_position                  = "TRIM_HORIZON"
  batch_size                         = 5
  maximum_batching_window_in_seconds = 10
  maximum_retry_attempts             = 3
  maximum_record_age_in_seconds      = 21600
  bisect_batch_on_function_error     = true
  function_response_types            = ["ReportBatchItemFailures"]

  filter_criteria {
    filter {
      pattern = jsonencode({
        eventName = ["INSERT"]
        dynamodb = {
          NewImage = {
            kind = { S = ["news"] }
          }
        }
      })
    }
  }

  destination_config {
    on_failure {
      destination_arn = aws_sqs_queue.summarize_dlq.arn
    }
  }

  tags = {
    component = "pipeline"
  }
}
