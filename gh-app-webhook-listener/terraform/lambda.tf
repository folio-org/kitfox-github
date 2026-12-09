# --- Shared Lambda Resources ---

locals {
  base_dir   = abspath("${path.module}/..")
  src_dir    = "${local.base_dir}/src"
  build_root = "${local.base_dir}/build"

  webhook_handler_function_name = "${var.app_name}-webhook-handler"
  check_processor_function_name = "${var.app_name}-check-processor"

  log_group_arn_prefix = "arn:aws:logs:${var.aws_region}:${data.aws_caller_identity.current.account_id}:log-group:/aws/lambda"

  lambda_assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action    = "sts:AssumeRole"
        Effect    = "Allow"
        Principal = { Service = "lambda.amazonaws.com" }
        Condition = {
          StringEquals = { "aws:SourceAccount" = data.aws_caller_identity.current.account_id }
        }
      }
    ]
  })

  ssm_kms_statements = [for statement in [
    local.use_secrets_manager || var.ssm_kms_key_arn == "" ? null : {
      Effect   = "Allow"
      Action   = ["kms:Decrypt"]
      Resource = var.ssm_kms_key_arn
    },
    local.use_secrets_manager || var.ssm_kms_key_arn != "" ? null : {
      Effect   = "Allow"
      Action   = ["kms:Decrypt"]
      Resource = "*"
      Condition = {
        StringEquals = { "kms:ViaService" = "ssm.${var.aws_region}.amazonaws.com" }
      }
    }
  ] : statement if statement != null]
}

# Webhook handler: reads the webhook secret and sends to the queue.
resource "aws_iam_role" "webhook_handler" {
  count = local.create_lambda_roles ? 1 : 0

  name               = "${var.app_name}-webhook-handler-role"
  assume_role_policy = local.lambda_assume_role_policy

  tags = var.tags
}

resource "aws_iam_role_policy" "webhook_handler" {
  count = local.create_lambda_roles ? 1 : 0

  name = "${var.app_name}-webhook-handler-policy"
  role = aws_iam_role.webhook_handler[0].id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = concat([
      {
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "${local.log_group_arn_prefix}/${local.webhook_handler_function_name}:*"
      },
      {
        Effect   = "Allow"
        Action   = ["sqs:SendMessage"]
        Resource = aws_sqs_queue.check_suite.arn
      },
      local.use_secrets_manager ? {
        Effect   = "Allow"
        Action   = ["secretsmanager:GetSecretValue"]
        Resource = one(aws_secretsmanager_secret.webhook_secret[*].arn)
        } : {
        Effect   = "Allow"
        Action   = ["ssm:GetParameter"]
        Resource = local.webhook_secret_ssm_parameter_arn
      }
    ], local.ssm_kms_statements)
  })
}

# Check processor: reads the GitHub App key and the events configuration, consumes the queue.
resource "aws_iam_role" "check_processor" {
  count = local.create_lambda_roles ? 1 : 0

  name               = "${var.app_name}-check-processor-role"
  assume_role_policy = local.lambda_assume_role_policy

  tags = var.tags
}

resource "aws_iam_role_policy" "check_processor" {
  count = local.create_lambda_roles ? 1 : 0

  name = "${var.app_name}-check-processor-policy"
  role = aws_iam_role.check_processor[0].id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = concat([
      {
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "${local.log_group_arn_prefix}/${local.check_processor_function_name}:*"
      },
      {
        Effect   = "Allow"
        Action   = ["sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:GetQueueAttributes"]
        Resource = aws_sqs_queue.check_suite.arn
      },
      {
        Effect   = "Allow"
        Action   = ["s3:GetObject"]
        Resource = "${aws_s3_bucket.app_config.arn}/*"
      },
      local.use_secrets_manager ? {
        Effect   = "Allow"
        Action   = ["secretsmanager:GetSecretValue"]
        Resource = one(aws_secretsmanager_secret.github_private_key[*].arn)
        } : {
        Effect   = "Allow"
        Action   = ["ssm:GetParameter"]
        Resource = local.private_key_ssm_parameter_arn
      }
    ], local.ssm_kms_statements)
  })
}

data "aws_region" "current" {}
data "aws_caller_identity" "current" {}
