provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      project    = var.project
      brand      = var.brand
      env        = "prod"
      stack      = "bootstrap"
      managed-by = "opentofu"
      repository = "github.com/${var.github_org}/${var.github_repo}"
      iac-path   = "infra/bootstrap"
    }
  }
}

data "aws_caller_identity" "current" {}
data "aws_partition" "current" {}

locals {
  account_id = data.aws_caller_identity.current.account_id
  partition  = data.aws_partition.current.partition
  region     = var.aws_region

  name          = var.project
  bucket_prefix = "${var.brand}-${var.project}"

  state_bucket_name = var.state_bucket_name

  github_sub = "repo:${var.github_org}@${var.github_owner_id}/${var.github_repo}@${var.github_repo_id}"
}
