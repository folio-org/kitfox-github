resource "aws_secretsmanager_secret" "webhook_secret" {
  count = local.use_secrets_manager ? 1 : 0

  name                    = "${var.app_name}-webhook-secret"
  description             = "GitHub webhook secret for signature validation"
  recovery_window_in_days = var.secret_recovery_window_days

  tags = var.tags
}

resource "aws_secretsmanager_secret_version" "webhook_secret_version" {
  count = local.use_secrets_manager && local.webhook_secret_provided ? 1 : 0

  secret_id                = aws_secretsmanager_secret.webhook_secret[0].id
  secret_string_wo         = var.github_webhook_secret
  secret_string_wo_version = parseint(substr(sha256(var.github_webhook_secret), 0, 12), 16)
}

resource "aws_secretsmanager_secret" "github_private_key" {
  count = local.use_secrets_manager ? 1 : 0

  name                    = "${var.app_name}-github-private-key"
  description             = "GitHub App private key for authentication"
  recovery_window_in_days = var.secret_recovery_window_days

  tags = var.tags
}

resource "aws_secretsmanager_secret_version" "github_private_key_version" {
  count = local.use_secrets_manager && local.private_key_provided ? 1 : 0

  secret_id                = aws_secretsmanager_secret.github_private_key[0].id
  secret_string_wo         = local.github_private_key
  secret_string_wo_version = parseint(substr(sha256(local.github_private_key), 0, 12), 16)
}

resource "aws_secretsmanager_secret_policy" "webhook_secret_policy" {
  count = local.use_secrets_manager ? 1 : 0

  secret_arn = aws_secretsmanager_secret.webhook_secret[0].arn

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect    = "Allow"
        Principal = { AWS = local.webhook_handler_role_arn }
        Action    = "secretsmanager:GetSecretValue"
        Resource  = "*"
      }
    ]
  })
}

resource "aws_secretsmanager_secret_policy" "github_private_key_policy" {
  count = local.use_secrets_manager ? 1 : 0

  secret_arn = aws_secretsmanager_secret.github_private_key[0].arn

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect    = "Allow"
        Principal = { AWS = local.check_processor_role_arn }
        Action    = "secretsmanager:GetSecretValue"
        Resource  = "*"
      }
    ]
  })
}
