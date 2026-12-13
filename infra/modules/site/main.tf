data "aws_cloudfront_cache_policy" "optimized" {
  name = "Managed-CachingOptimized"
}

locals {
  publish_role_name = "${var.name}-gh-publish"
}
