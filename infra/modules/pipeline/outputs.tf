output "table_name" {
  description = "Tabla DynamoDB de noticias."
  value       = aws_dynamodb_table.news.name
}

output "table_arn" {
  description = "ARN de la tabla DynamoDB de noticias."
  value       = aws_dynamodb_table.news.arn
}

output "function_names" {
  description = "Lambdas del pipeline. El workflow deploy-pipeline publica su código."
  value = {
    ingest    = aws_lambda_function.ingest.function_name
    summarize = aws_lambda_function.summarize.function_name
  }
}

output "summarize_dlq_url" {
  description = "Cola con los registros que agotaron los reintentos de resumen."
  value       = aws_sqs_queue.summarize_dlq.url
}

output "alerts_topic_arn" {
  description = "Tópico SNS de alarmas."
  value       = aws_sns_topic.alerts.arn
}
