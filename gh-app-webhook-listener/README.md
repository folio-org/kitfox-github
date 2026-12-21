# GitHub Application Webhook Listener

A generic, lightweight GitHub App webhook listener that orchestrates GitHub Actions workflows. This serverless application acts as a bridge between GitHub webhooks and GitHub Actions, enabling workflows to respond to events that GitHub Actions cannot directly handle.

## Architecture Overview

This webhook listener acts as a **thin orchestrator** between GitHub webhooks and GitHub Actions workflows. It receives webhook events and triggers appropriate workflows to perform the actual business logic.

```
GitHub Event → Webhook → AWS Lambda → Trigger Workflow → GitHub Actions
                              ↓
                         Update Check Run
```

## Key Components

### 1. AWS Infrastructure (Serverless)
- **API Gateway**: Receives GitHub webhooks
- **Lambda Functions**:
  - `webhook_handler`: Validates webhooks and queues events
  - `check_processor`: Processes events and triggers workflows
- **SQS**: Async message queue for reliable processing
- **S3**: Configuration storage (optional for event mappings)
- **Secrets Manager or SSM Parameter Store**: GitHub App credentials (see [Credentials store](#credentials-store))

### 2. GitHub App Configuration
- **Permissions Required**:
  - Checks: Read & Write
  - Actions: Read & Write
  - Pull Requests: Read
  - Contents: Read
- **Events**: the App must be subscribed to every event the mapping file uses. The shipped configuration uses `pull_request`, `push`, `check_suite`, `check_run`, `merge_group` and `workflow_run`. An unsubscribed event never reaches the listener, so its mappings silently never fire.

### 3. Workflow Orchestration
The app triggers workflows in your specified repository to handle all business logic and update check run status.

## How It Works

### 1. Event Reception
When a GitHub event occurs (e.g., PR created/updated), GitHub sends a webhook to the configured endpoint.

### 2. Webhook Processing
```python
# Lambda receives webhook
webhook_handler → validate signature → queue to SQS → return 200 OK
```

### 3. Workflow Triggering
```python
# Process from SQS
check_processor → create check run → trigger workflow → monitor status
```

**Error handling & retries**: GitHub API calls in `check_processor` retry transient failures
(HTTP 429/5xx and connection/timeout errors) with exponential backoff. If a `workflow_dispatch`
still fails after retries, the error is **not** swallowed — the record raises, so the SQS message
is returned to the queue and retried up to `sqs_max_receive_count` times before landing in the
dead-letter queue (`<app_name>-check-suite-dlq`). This prevents a transient GitHub error from
silently dropping a dispatch.

### 4. Status Updates
The triggered workflow updates the check run status as it progresses.

## Installation

### Prerequisites
- AWS Account with appropriate permissions
- GitHub App created and configured
- Terraform installed (>= 1.11)
- Python 3.11+ for local development
- `bash`, `python` or `python3` with `pip`, and `zip` on the machine that runs Terraform (they build the check processor package)

### Quick Start

1. **Clone the repository**
```bash
git clone <repository>
cd gh-app-webhook-listener
```

2. **Configure your deployment**
```bash
cp terraform/environments/example.tfvars terraform/environments/your-app.tfvars
# Edit your-app.tfvars with your configuration
```

3. **Deploy with Terraform**
```bash
cd terraform
terraform init
terraform plan -var-file=environments/your-app.tfvars \
               -var="github_webhook_secret=your-secret"
terraform apply -var-file=environments/your-app.tfvars \
                -var="github_webhook_secret=your-secret"
```

Note: Terraform will automatically package the Lambda functions during deployment.

4. **Configure GitHub App**
- Update webhook URL with the API Gateway endpoint from Terraform output
- Set webhook secret to match your configuration

## Configuration

### Terraform Variables

#### Core Variables
| Variable                  | Description                    | Example                 |
|---------------------------|--------------------------------|-------------------------|
| `app_name`                | Your application instance name | `my-app`, `eureka-ci`   |
| `github_app_id`           | GitHub App ID (or `github_app_id_ssm_parameter`) | `123456` |
| `github_installation_id`  | GitHub App Installation ID (or `github_installation_id_ssm_parameter`) | `567890` |
| `github_private_key_path` | Path to GitHub App private key | `~/.ssh/github-app.pem` |
| `github_webhook_secret`   | Webhook secret (pass via CLI)  | `your-secret-here`      |

#### GitHub Events Configuration Variables
| Variable                          | Description                                   | Default                                    |
|-----------------------------------|-----------------------------------------------|--------------------------------------------|
| `github_events_config_file`       | Path to events configuration JSON             | `./environments/github_events_config.json` |
| `github_events_config_s3_enabled` | Upload config to S3 (vs bundling with Lambda) | `true`                                     |

#### Reliability & DLQ Alerting
| Variable                 | Description                                                              | Default |
|--------------------------|--------------------------------------------------------------------------|---------|
| `sqs_max_receive_count`  | Times a message is retried before moving to the dead-letter queue        | `3`     |
| `sqs_visibility_timeout` | Seconds a message is hidden between retries                              | `300`   |
| `dlq_alarm_emails`       | Email addresses subscribed to the DLQ alarm SNS topic (empty list = none) | `[]`    |

A CloudWatch alarm (`<app_name>-check-suite-dlq-not-empty`) fires when any message lands in the
dead-letter queue and notifies the `<app_name>-check-suite-dlq-alerts` SNS topic. Set
`dlq_alarm_emails` to also receive the alert by email (each address must confirm the SNS subscription).

#### Route 53 DNS Configuration (Optional)
| Variable              | Description                          | Example           | Default  |
|-----------------------|--------------------------------------|-------------------|----------|
| `enable_route53`      | Enable Route 53 DNS record creation  | `true` or `false` | `false`  |
| `route53_zone_name`   | Existing Route 53 hosted zone domain | `ci.folio.org`    | `""`     |
| `route53_record_name` | DNS record name to create            | `eureka-ci`       | `""`     |

When Route 53 is enabled, it will create an alias A record in your existing hosted zone. For example:
- Zone: `ci.folio.org`
- Record: `eureka-ci`
- Result: `eureka-ci.ci.folio.org` → Your API Gateway endpoint

#### Credentials store
| Variable                               | Description                                                                 | Default          |
|----------------------------------------|-----------------------------------------------------------------------------|------------------|
| `credentials_store`                    | `secretsmanager` or `ssm`                                                   | `secretsmanager` |
| `github_private_key_ssm_parameter`     | SecureString parameter with the App private key (PEM); empty = `/<app_name>/github-app-private-key` | `""` |
| `github_webhook_secret_ssm_parameter`  | SecureString parameter with the App webhook secret; empty = `/<app_name>/webhook-secret` | `""` |
| `github_app_id_ssm_parameter`          | Parameter with the App ID; used instead of `github_app_id` when set         | `""`             |
| `github_installation_id_ssm_parameter` | Parameter with the installation ID; used instead of `github_installation_id` when set | `""`   |
| `ssm_kms_key_arn`                      | KMS key of the SecureString parameters; empty means `alias/aws/ssm`         | `""`             |
| `secret_recovery_window_days`          | Recovery window of the Secrets Manager secrets                              | `7`              |

With either store the credential values never reach the Terraform state: they are written through write-only
attributes, and only a short hash of each value is kept to detect changes.

- **`secretsmanager`** (default): the stack creates the `<app_name>-webhook-secret` and `<app_name>-github-private-key` secrets
  and writes a new version (`secret_string_wo`) when `github_webhook_secret` or `github_private_key` /
  `github_private_key_path` is passed. Without a passed value the secret must already hold one. A deleted secret can be
  restored during `secret_recovery_window_days`. Each secret's resource policy admits only the function that reads it.
- **`ssm`**: the stack creates no secrets. The private key (PEM) and the webhook secret (equal to the one configured
  in the GitHub App) live in two SecureString parameters, which the Lambdas read at runtime
  (`GITHUB_PRIVATE_KEY_SSM_PARAMETER`, `WEBHOOK_SECRET_SSM_PARAMETER`). For each of them:

  | Value passed (`github_webhook_secret`, `github_private_key` / `github_private_key_path`) | Parameter exists | Result |
  |-----|-----|------------------------------------------------------|
  | yes | no  | the stack creates the parameter                      |
  | yes | yes | the stack overwrites its value and manages it from then on |
  | no  | yes | the existing parameter is used as is                 |
  | no  | no  | `terraform plan` fails                               |

  A passed value is written through a write-only attribute (`value_wo`). A parameter written by the stack has
  `prevent_destroy`: before
  `terraform destroy`, or before you stop passing its value, run
  `terraform state rm 'aws_ssm_parameter.webhook_secret[0]'` (or `github_private_key[0]`). The parameter then stays
  in Parameter Store.

  Writing a parameter needs `ssm:PutParameter`, `ssm:AddTagsToResource` and, for a customer managed key,
  `kms:Encrypt` for the identity that runs Terraform. Checking an existing one needs `ssm:GetParameter`.

  The App ID and installation ID are not secrets: when `*_ssm_parameter` is set for them, Terraform resolves the value
  at plan time.

#### Existing IAM roles
| Variable                          | Description                                                               | Default |
|-----------------------------------|---------------------------------------------------------------------------|---------|
| `lambda_execution_role_arn`       | Existing role for both Lambda functions; the stack creates no Lambda role | `""`    |
| `api_gateway_cloudwatch_role_arn` | Existing role for API Gateway CloudWatch logging                          | `""`    |
| `manage_api_gateway_account`      | Whether the stack manages the account-level API Gateway CloudWatch setting | `true` |

Without `lambda_execution_role_arn` the stack creates one role per function, each with only what that function uses:

| Role | Permissions |
|------|-------------|
| `<app_name>-webhook-handler-role` | write to its own log group; `sqs:SendMessage` on the queue; read the webhook secret |
| `<app_name>-check-processor-role` | write to its own log group; receive and delete from the queue; `s3:GetObject` on the configuration bucket; read the App private key |

Both trust only `lambda.amazonaws.com` from this account. The log groups are created by the stack before the
functions, so neither role can create log groups.

Use the variables above where IAM roles may only be created outside this stack. An existing Lambda execution role must
trust `lambda.amazonaws.com` and allow:
- `logs:CreateLogStream`, `logs:PutLogEvents` on the two function log groups;
- `sqs:SendMessage`, `sqs:ReceiveMessage`, `sqs:DeleteMessage`, `sqs:GetQueueAttributes` on the
  `<app_name>-check-suite-queue` queue (the queue has no resource policy);
- `s3:GetObject` on the objects of the `<app_name>-config-<account_id>` bucket;
- reading the credentials:
  - `secretsmanager:GetSecretValue` on the two secrets, or
  - `ssm:GetParameter` on the two parameters and `kms:Decrypt` on their KMS key (for `alias/aws/ssm`, condition
    `kms:ViaService = ssm.<region>.amazonaws.com`).

An existing API Gateway role must trust `apigateway.amazonaws.com` and have the
`AmazonAPIGatewayPushToCloudWatchLogs` managed policy.

The API Gateway CloudWatch role (`aws_api_gateway_account`) is a single setting shared by every REST API in the
account and region. If it is already managed elsewhere, set `manage_api_gateway_account = false`: the stack then
neither changes that setting nor creates the API Gateway role.

#### Request filtering and dispatch limits
| Variable                               | Description                                                                 | Default |
|----------------------------------------|-----------------------------------------------------------------------------|---------|
| `restrict_to_github_hooks`             | Admit only GitHub's webhook delivery addresses (API Gateway resource policy); leave off when deliveries do not come from github.com, e.g. GitHub Enterprise with its own egress | `false` |
| `github_hooks_cidrs`                   | CIDRs admitted with `restrict_to_github_hooks`; empty = the `hooks` list of `https://api.github.com/meta`, read at plan time | `[]` |
| `allowed_org`                          | Only deliveries for repositories of this owner are accepted; empty = no check | `""`  |
| `dispatch_allowed_repositories`        | `owner/name` patterns the processor may dispatch to; empty = the targets of the events configuration file at deploy time | `[]` |
| `disable_execute_api_endpoint`         | Make the API reachable only through the custom domain                       | `false` |
| `api_throttling_rate_limit` / `api_throttling_burst_limit` | Stage throttling                                        | `20` / `40` |
| `webhook_handler_reserved_concurrency` / `check_processor_reserved_concurrency` | Reserved concurrency; `null` = unreserved | `null` |
| `log_retention_days`                   | Retention of the Lambda and API access log groups                           | `90`    |

GitHub's delivery addresses change rarely; with `restrict_to_github_hooks` re-run `terraform apply` when the `hooks`
list of the meta API changes.

### GitHub Events Configuration

Configure event-to-workflow mappings in your events configuration file (e.g., `terraform/environments/github_events_config.json`):

```json
{
  "version": "1.0.0",
  "description": "GitHub events to workflow mapping configuration",
  "event_mappings": [
    {
      "event_type": "check_suite",
      "actions": ["requested", "rerequested"],
      "repository_patterns": [
        {
          "owner": "folio-org",
          "repository": "app-*",
          "branches": "*",
          "workflows": [
            {
              "owner": "{owner}",
              "repository": "{repository}",
              "workflow_file": "pr-check.yml",
              "ref": "master",
              "inputs": {
                "pr_number": "{pr_number}",
                "head_sha": "{head_sha}"
              }
            }
          ]
        }
      ]
    },
    {
      "event_type": "pull_request",
      "actions": ["opened", "reopened", "synchronize"],
      "repository_patterns": [
        {
          "owner": "folio-org",
          "repository": "app-*",
          "branches": "*",
          "workflows": [
            {
              "owner": "{owner}",
              "repository": "{repository}",
              "workflow_file": "pr-check.yml",
              "ref": "master",
              "inputs": {
                "pr_number": "{pr_number}",
                "head_sha": "{head_sha}"
              }
            }
          ]
        }
      ]
    }
  ]
}
```

The sample above is illustrative. The deployed file carries more mappings than shown, across `pull_request`,
`push`, `check_suite`, `check_run` and `merge_group`, for both `app-*` and `platform-lsp`.

#### repository_patterns fields

| Field | Description |
|-------|-------------|
| `owner` | fnmatch pattern, or list of patterns, against the repository owner |
| `repository` | fnmatch pattern, or list of patterns, against the repository name |
| `branches` | `"*"`, a single pattern, a list of patterns, or `{"base": [...], "head": [...]}`. Matched against the base branch for `pull_request`, the pushed ref for `push` |
| `file_patterns` | `push` only: dispatch only when a changed path matches. Omit to match any push |
| `conclusions` | `workflow_run` only: run conclusions to dispatch on (`success`, `failure`, ...). Omit to match any |
| `workflow_paths` | `workflow_run` only: fnmatch patterns against the run's workflow file. Omit to match any |
| `workflows` | Workflows to dispatch. Every entry is dispatched inside a single try block, so a rejected dispatch fails the whole record — keep only workflows that accept the inputs given |

Input values support these placeholders: `{owner}`, `{repository}`, `{head_sha}`, `{head_branch}`,
`{base_branch}`, `{base_sha}`, `{pr_number}`, `{merged}`, `{is_merge_group}`, `{event_id}`,
`{check_suite_id}`, and for `workflow_run` events `{run_id}`, `{conclusion}`, `{workflow_path}`, `{run_event}` and
`{run_title}` (the run's title).
Every key passed must be a declared `workflow_dispatch` input on the target workflow at
the configured `ref`; an undeclared key makes GitHub reject the dispatch with `422 Unexpected inputs
provided`, and the message ends up in the DLQ after three retries.

#### push mappings

`push` is the event that drives declarative branch-ruleset provisioning:

```json
{
  "event_type": "push",
  "repository_patterns": [
    {
      "owner": "folio-org",
      "repository": "app-*",
      "branches": "master",
      "file_patterns": [".github/update-config.yml"],
      "workflows": [
        {
          "owner": "folio-org",
          "repository": "kitfox-github",
          "workflow_file": "branch-ruleset-automation.yml",
          "ref": "master",
          "inputs": {
            "repo_owner": "{owner}",
            "repo_name": "{repository}",
            "head_sha": "{head_sha}"
          }
        }
      ]
    },
    { "owner": "folio-org", "repository": "platform-lsp", "...": "same shape" }
  ]
}
```

`file_patterns` is matched against the union of `added`, `modified` and `removed` across the push's
`commits`. A push carrying an empty `commits` array, such as a force-push or a branch creation, matches
nothing and does not dispatch.

#### workflow_run mappings

`branches` is matched against the run's head branch.

```json
{
  "event_type": "workflow_run",
  "actions": ["completed"],
  "repository_patterns": [
    {
      "owner": "folio-org",
      "repository": ["mod-*", "edge-*"],
      "branches": "*",
      "conclusions": ["success"],
      "workflow_paths": [".github/workflows/build.yml"],
      "workflows": [
        {
          "owner": "folio-org",
          "repository": "kitfox-github",
          "workflow_file": "after-module-build.yml",
          "ref": "master",
          "inputs": {
            "source_repository": "{repository}",
            "run_id": "{run_id}",
            "head_sha": "{head_sha}"
          }
        }
      ]
    }
  ]
}
```

### Deployed and example config files

`terraform/environments/github_events_config.json` is the deployed file and the source of truth for the mappings.
`config/github_events_config.example.json` only shows the format and does not follow the deployed file. The listener
reads the deployed file from S3 on every invocation with no caching, so `terraform apply` is enough to roll out a
mapping change; no Lambda redeploy is required.

### Lambda Packaging

#### Method 1: Terraform-native packaging (Recommended)
Terraform automatically packages Lambda functions during deployment using the `archive_file` data source and `null_resource` provisioners. No manual steps required.

#### Method 2: Manual packaging
```bash
python scripts/package_lambda.py
```
This creates optimized packages for each Lambda function in the `build/` directory.

### Project Structure
```
gh-app-webhook-listener/
├── src/
│   ├── webhook_handler/   # Webhook handler Lambda
│   │   ├── handler.py     # Main handler function
│   │   └── requirements.txt
│   ├── check_processor/   # Check processor Lambda
│   │   ├── handler.py     # Main handler function
│   │   └── requirements.txt
│   └── common/           # Shared utilities
│       ├── credentials.py        # Credential read from SSM or Secrets Manager
│       ├── github_client.py      # GitHub API client
│       └── workflow_trigger.py   # Workflow triggering logic
├── terraform/            # Infrastructure as code
│   ├── environments/     # Environment-specific configs
│   │   ├── example.tfvars
│   │   ├── eureka-ci.tfvars
│   │   └── github_events_config.json
│   ├── locals.tf        # Credentials store, IAM role selection, dispatch allowlist
│   ├── lambda.tf        # Per-function IAM roles
│   ├── lambda_webhook_handler.tf  # Webhook handler config
│   ├── lambda_check_processor.tf  # Check processor config
│   ├── api_gateway.tf   # API Gateway configuration
│   ├── sqs.tf           # SQS queue configuration
│   ├── s3.tf            # S3 bucket for config storage
│   ├── secrets.tf       # Secrets Manager configuration
│   ├── ssm_parameters.tf # SSM Parameter Store credentials
│   ├── route53.tf       # Route 53 DNS configuration
│   └── *.tf             # Other Terraform resources
├── config/              # Application configuration templates
│   └── github_events_config.example.json
├── scripts/             # Build and deployment scripts
│   ├── package_lambda.py # Manual packaging script
│   └── check_app_auth.py # Manual check of the App credentials
├── tests/               # Unit tests (python -m unittest, run from tests/)
└── build/               # Generated Lambda packages (gitignored)
```

### Lambda Function Architecture

The Lambda functions are separated for optimal performance:

1. **webhook_handler**: Lightweight function that validates incoming webhooks
   - Dependencies: boto3 from the Lambda runtime only; packaged without an install step
   - Responsibilities: webhook validation (see [Security](#security)), SQS queuing

2. **check_processor**: Processes events and interacts with GitHub API
   - Dependencies: boto3, requests, PyJWT
   - Responsibilities: matching events to the configured workflows, workflow dispatch. A configuration that cannot be
     loaded fails the invocation, so the messages are retried and dead-lettered instead of dropped

3. **common**: Shared utilities used by the check processor
   - `credentials.py`: reads the App private key from SSM Parameter Store or Secrets Manager, cached per instance
   - `github_client.py`: GitHub API client with JWT authentication, repository-scoped tokens, timeouts and transient-error retry
   - `workflow_trigger.py`: workflow dispatch, limited to the allowlisted repositories (raises on failure so a failed dispatch is retried/dead-lettered, not swallowed)

## Monitoring

- **CloudWatch Logs**: All Lambda executions are logged
- **SQS Metrics**: Monitor queue depth and processing rate
- **API Gateway Metrics**: Track webhook delivery success
- **DLQ Alarm**: `<app_name>-check-suite-dlq-not-empty` fires (via the `<app_name>-check-suite-dlq-alerts` SNS topic) when a message lands in the dead-letter queue — a webhook that failed processing or a dispatch that failed every retry. Subscribe endpoints with `dlq_alarm_emails`.

## Security

**Endpoint**
- With `restrict_to_github_hooks`, the API Gateway resource policy admits only GitHub's webhook delivery addresses
  (`hooks` from the meta API).
- Stage throttling; access logs record request metadata only, never headers or bodies.
- The custom domain requires TLS 1.2; `disable_execute_api_endpoint` removes the default endpoint.

**Webhook handler**
- The HMAC-SHA256 signature is checked against the raw body, after base64 decoding when API Gateway encodes it.
- Bodies over 240 KB are rejected (the payload is forwarded to SQS, whose limit is 256 KB).
- Only routed event types are queued (`pull_request`, `push`, `check_suite`, `check_run`, `merge_group`,
  `workflow_run`); `ping` is answered, other events are ignored.
- A delivery for another App installation, or for another owner than `allowed_org`, is rejected.
- Request bodies, headers and signatures are not logged.

**Check processor**
- Every installation token is limited to the target repository and to `actions: write`.
- Workflows are dispatched only to repositories in the dispatch allowlist, which is fixed at deploy time from
  `dispatch_allowed_repositories` or the events configuration file. A configuration changed later in S3 cannot
  redirect a dispatch elsewhere.
- All GitHub API calls have a timeout; `Retry-After` is honoured up to 30 seconds.

**Credentials and infrastructure**
- The App private key and the webhook secret live in SSM SecureString parameters or Secrets Manager, written
  write-only: they are not stored in the Terraform state.
- One IAM role per function, each limited to its own resources (see [Existing IAM roles](#existing-iam-roles)).
- The queues use SQS-managed encryption and have no resource policy; the configuration bucket is private, encrypted,
  versioned and requires TLS.

## Customization

This is a generic webhook listener that can be adapted for various use cases:

1. **Different GitHub Events**: Modify the events configuration to process different event types
2. **Custom Workflows**: Update the event mappings to trigger your specific workflows
3. **Additional Processing**: Add custom logic in the Lambda functions
4. **Multiple Apps**: Deploy multiple instances with different `app_name` values

## Examples

### Deploy for Your Application

1. Create a new tfvars file:
```hcl
# terraform/environments/my-app.tfvars
app_name                = "my-app"
github_app_id           = "987654"
github_installation_id  = "123456"
github_private_key_path = "~/.ssh/my-app.pem"

tags = {
  AppName   = "my-app"
  Project   = "GitHub Webhook Listener"
  ManagedBy = "Terraform"
}
```

2. Deploy:
```bash
terraform apply -var-file=environments/my-app.tfvars \
                -var="github_webhook_secret=$SECRET"
```

### Deploy with Custom Domain (Route 53)

To use a custom domain for your webhook endpoint:

1. Update your tfvars file:
```hcl
# Enable Route 53 DNS
enable_route53      = true
route53_zone_name   = "ci.folio.org"       # Your existing hosted zone
route53_record_name = "my-app"             # Creates my-app.ci.folio.org
```

2. Deploy:
```bash
terraform apply -var-file=environments/your-app.tfvars \
                -var="github_webhook_secret=$SECRET"
```

3. Use the custom domain in your GitHub App:
   - Webhook URL: `https://my-app.ci.folio.org/webhook`

### Multiple Environment Deployment

You can deploy multiple instances for different environments or applications:

```bash
# Development environment
terraform workspace new dev
terraform apply -var-file=environments/dev-app.tfvars

# Production environment
terraform workspace new prod
terraform apply -var-file=environments/prod-app.tfvars
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests: `cd tests && python -m unittest`
5. Submit a pull request
