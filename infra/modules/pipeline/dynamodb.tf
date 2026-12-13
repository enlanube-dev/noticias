resource "aws_dynamodb_table" "news" {
  name                        = var.name
  billing_mode                = "PAY_PER_REQUEST"
  hash_key                    = "id"
  deletion_protection_enabled = true
  stream_enabled              = true
  stream_view_type            = "NEW_IMAGE"

  attribute {
    name = "id"
    type = "S"
  }

  attribute {
    name = "feed"
    type = "S"
  }

  attribute {
    name = "published_at"
    type = "S"
  }

  global_secondary_index {
    name            = "by_date"
    projection_type = "ALL"

    key_schema {
      attribute_name = "feed"
      key_type       = "HASH"
    }

    key_schema {
      attribute_name = "published_at"
      key_type       = "RANGE"
    }
  }

  point_in_time_recovery {
    enabled = true
  }

  tags = {
    component  = "pipeline"
    visibility = "private"
  }
}
