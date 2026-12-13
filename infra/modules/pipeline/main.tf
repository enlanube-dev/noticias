data "aws_caller_identity" "current" {}

locals {
  account_id = data.aws_caller_identity.current.account_id

  ingest_name    = "${var.name}-ingest"
  summarize_name = "${var.name}-summarize"
}
