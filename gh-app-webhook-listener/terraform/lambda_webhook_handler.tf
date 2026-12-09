data "archive_file" "webhook_handler" {
  type        = "zip"
  output_path = "${local.build_root}/webhook_handler.zip"

  source {
    content  = file("${local.src_dir}/webhook_handler/handler.py")
    filename = "webhook_handler/handler.py"
  }
}

resource "aws_cloudwatch_log_group" "webhook_handler_logs" {
  name              = "/aws/lambda/${local.webhook_handler_function_name}"
  retention_in_days = var.log_retention_days

  tags = var.tags
}

resource "aws_lambda_function" "webhook_handler" {
  filename                       = data.archive_file.webhook_handler.output_path
  source_code_hash               = data.archive_file.webhook_handler.output_base64sha256
  function_name                  = local.webhook_handler_function_name
  role                           = local.webhook_handler_role_arn
  handler                        = "webhook_handler.handler.handler"
  runtime                        = local.lambda_runtime
  architectures                  = [local.lambda_arch]
  timeout                        = var.lambda_timeout
  memory_size                    = var.lambda_memory
  reserved_concurrent_executions = var.webhook_handler_reserved_concurrency

  environment {
    variables = merge({
      SQS_QUEUE_URL          = aws_sqs_queue.check_suite.url
      GITHUB_INSTALLATION_ID = local.github_installation_id
      ALLOWED_ORG            = var.allowed_org
      ENVIRONMENT            = terraform.workspace
      LOG_LEVEL              = "INFO"
    }, local.credential_env_webhook)
  }

  depends_on = [
    aws_cloudwatch_log_group.webhook_handler_logs,
    aws_iam_role_policy.webhook_handler,
    aws_ssm_parameter.webhook_secret,
    aws_secretsmanager_secret_version.webhook_secret_version
  ]

  lifecycle {
    precondition {
      condition     = var.github_installation_id != "" || var.github_installation_id_ssm_parameter != ""
      error_message = "Set github_installation_id or github_installation_id_ssm_parameter."
    }
  }

  tags = var.tags
}

resource "aws_lambda_permission" "api_gateway" {
  statement_id  = "AllowAPIGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.webhook_handler.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_api_gateway_rest_api.webhook_api.execution_arn}/${aws_api_gateway_stage.app.stage_name}/POST/webhook"
}
