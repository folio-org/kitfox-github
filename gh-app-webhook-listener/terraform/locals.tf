data "aws_ssm_parameter" "github_app_id" {
  count = var.github_app_id_ssm_parameter != "" ? 1 : 0
  name  = var.github_app_id_ssm_parameter
}

data "aws_ssm_parameter" "github_installation_id" {
  count = var.github_installation_id_ssm_parameter != "" ? 1 : 0
  name  = var.github_installation_id_ssm_parameter
}

data "http" "github_meta" {
  count = var.restrict_to_github_hooks && length(var.github_hooks_cidrs) == 0 ? 1 : 0

  url             = "https://api.github.com/meta"
  request_headers = { Accept = "application/vnd.github+json" }

  lifecycle {
    postcondition {
      condition     = self.status_code == 200
      error_message = "Could not read https://api.github.com/meta to get the GitHub hooks CIDRs; set github_hooks_cidrs."
    }
  }
}

locals {
  use_secrets_manager  = var.credentials_store == "secretsmanager"
  create_lambda_roles  = var.lambda_execution_role_arn == ""
  create_apigw_cw_role = var.api_gateway_cloudwatch_role_arn == ""

  webhook_handler_role_arn = local.create_lambda_roles ? one(aws_iam_role.webhook_handler[*].arn) : var.lambda_execution_role_arn
  check_processor_role_arn = local.create_lambda_roles ? one(aws_iam_role.check_processor[*].arn) : var.lambda_execution_role_arn

  events_config = jsondecode(file(var.github_events_config_file))
  events_config_dispatch_targets = distinct(flatten([
    for mapping in local.events_config.event_mappings : [
      for pattern in mapping.repository_patterns : [
        for workflow in pattern.workflows : [
          for owner in(workflow.owner == "{owner}" ? flatten([pattern.owner]) : [workflow.owner]) : [
            for repository in(workflow.repository == "{repository}" ? flatten([pattern.repository]) : [workflow.repository]) :
            "${owner}/${repository}"
          ]
        ]
      ]
    ]
  ]))
  dispatch_allowed_repositories = length(var.dispatch_allowed_repositories) > 0 ? var.dispatch_allowed_repositories : local.events_config_dispatch_targets

  github_app_id          = var.github_app_id_ssm_parameter != "" ? data.aws_ssm_parameter.github_app_id[0].value : var.github_app_id
  github_installation_id = var.github_installation_id_ssm_parameter != "" ? data.aws_ssm_parameter.github_installation_id[0].value : var.github_installation_id

  apigw_cw_role_arn = local.create_apigw_cw_role ? one(aws_iam_role.api_gateway_cloudwatch[*].arn) : var.api_gateway_cloudwatch_role_arn

  github_private_key = var.github_private_key != "" ? var.github_private_key : (var.github_private_key_path != "" ? file(var.github_private_key_path) : "")

  webhook_secret_provided = nonsensitive(var.github_webhook_secret != "")
  private_key_provided    = nonsensitive(local.github_private_key != "")

  webhook_secret_ssm_parameter = coalesce(var.github_webhook_secret_ssm_parameter, "/${var.app_name}/webhook-secret")
  private_key_ssm_parameter    = coalesce(var.github_private_key_ssm_parameter, "/${var.app_name}/github-app-private-key")

  write_webhook_secret_ssm = !local.use_secrets_manager && local.webhook_secret_provided
  write_private_key_ssm    = !local.use_secrets_manager && local.private_key_provided

  ssm_parameter_arn_prefix         = "arn:aws:ssm:${var.aws_region}:${data.aws_caller_identity.current.account_id}:parameter"
  webhook_secret_ssm_parameter_arn = "${local.ssm_parameter_arn_prefix}/${trimprefix(local.webhook_secret_ssm_parameter, "/")}"
  private_key_ssm_parameter_arn    = "${local.ssm_parameter_arn_prefix}/${trimprefix(local.private_key_ssm_parameter, "/")}"

  credential_env_webhook = local.use_secrets_manager ? tomap({
    WEBHOOK_SECRET_ARN = one(aws_secretsmanager_secret.webhook_secret[*].arn)
    }) : tomap({
    WEBHOOK_SECRET_SSM_PARAMETER = local.webhook_secret_ssm_parameter
  })

  credential_env_processor = local.use_secrets_manager ? tomap({
    GITHUB_PRIVATE_KEY_ARN = one(aws_secretsmanager_secret.github_private_key[*].arn)
    }) : tomap({
    GITHUB_PRIVATE_KEY_SSM_PARAMETER = local.private_key_ssm_parameter
  })

  github_hooks_cidrs = !var.restrict_to_github_hooks ? [] : (
    length(var.github_hooks_cidrs) > 0 ? var.github_hooks_cidrs : jsondecode(data.http.github_meta[0].response_body).hooks
  )
}
