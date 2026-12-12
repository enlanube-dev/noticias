provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      project    = var.project
      brand      = var.brand
      env        = "prod"
      stack      = "prod"
      managed-by = "opentofu"
      repository = "github.com/${var.github_org}/${var.github_repo}"
      iac-path   = "infra/envs/prod"
    }
  }
}

data "aws_caller_identity" "current" {}
data "aws_partition" "current" {}

locals {
  account_id    = data.aws_caller_identity.current.account_id
  partition     = data.aws_partition.current.partition
  name          = var.project
  bucket_prefix = "${var.brand}-${var.project}"

  workload_role_path    = "/${var.project}/"
  workload_boundary_arn = "arn:${local.partition}:iam::${local.account_id}:policy/bootstrap/${var.project}-workload-boundary"
}
