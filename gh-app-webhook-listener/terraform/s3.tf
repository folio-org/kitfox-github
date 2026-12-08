# S3 bucket for application configuration
resource "aws_s3_bucket" "app_config" {
  bucket = "${var.app_name}-config-${data.aws_caller_identity.current.account_id}"

  tags = var.tags
}

resource "aws_s3_bucket_versioning" "app_config_versioning" {
  bucket = aws_s3_bucket.app_config.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "app_config_encryption" {
  bucket = aws_s3_bucket.app_config.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "app_config_public_access" {
  bucket = aws_s3_bucket.app_config.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_policy" "app_config_policy" {
  bucket = aws_s3_bucket.app_config.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "AllowProcessorRead"
        Effect    = "Allow"
        Principal = { AWS = local.check_processor_role_arn }
        Action    = ["s3:GetObject"]
        Resource  = "${aws_s3_bucket.app_config.arn}/*"
      },
      {
        Sid       = "DenyInsecureTransport"
        Effect    = "Deny"
        Principal = "*"
        Action    = "s3:*"
        Resource  = [aws_s3_bucket.app_config.arn, "${aws_s3_bucket.app_config.arn}/*"]
        Condition = { Bool = { "aws:SecureTransport" = "false" } }
      }
    ]
  })

  depends_on = [aws_s3_bucket_public_access_block.app_config_public_access]
}

# Upload GitHub events configuration file if S3 is enabled
resource "aws_s3_object" "github_events_config" {
  count = var.github_events_config_s3_enabled ? 1 : 0

  bucket = aws_s3_bucket.app_config.id
  key    = "github_events_config.json"
  source = var.github_events_config_file
  etag   = filemd5(var.github_events_config_file)

  tags = var.tags
}
