data "aws_caller_identity" "current" {}
data "aws_region" "current" {}
data "aws_partition" "current" {}

locals {
  account_id = data.aws_caller_identity.current.account_id
  region     = data.aws_region.current.region
  partition  = data.aws_partition.current.partition

  uses_openrouter          = var.llm_provider == "openrouter"
  openrouter_parameter_arn = "arn:${local.partition}:ssm:${local.region}:${local.account_id}:parameter${var.openrouter_api_key_parameter}"

  ingest_name    = "${var.name}-ingest"
  summarize_name = "${var.name}-summarize"
}
