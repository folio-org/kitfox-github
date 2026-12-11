# Platform Release PR Check

Validates a platform-lsp pull request against a PR-cadence branch: the platform descriptor against the application
registry, then a Stripes dependency install. The result is published as the `eureka-ci/release-platform-validation`
check run on the PR's head commit. It documents
[`platform-release-pr-check.yml`](../../workflows/platform-release-pr-check.yml), which runs in kitfox-github.

## Trigger

- Webhook listener dispatch (`workflow_dispatch` in kitfox-github) for platform-lsp events: `pull_request`
  (opened, reopened, ready_for_review), `check_suite` (requested, rerequested) and `check_run`
  (requested_action, the **Re-run Checks** button). A new commit on an open PR is checked once, through
  `check_suite`; `pull_request` does not include `synchronize`, which would start a second run. Mapping:
  [`github_events_config.json`](../../../gh-app-webhook-listener/terraform/environments/github_events_config.json).
- Manual `workflow_dispatch` in kitfox-github with the same inputs.

## Inputs

| Input | Type | Required/Default | Description |
|-------|------|------------------|-------------|
| `repo_owner` | string | required, `folio-org` | Owner of the validated repository |
| `repo_name` | string | required, `platform-lsp` | Validated repository; any other value fails |
| `pr_number` | string | required | Pull request number |
| `head_sha` | string | required | Full 40-character head commit SHA |
| `node-version` | string | required, `22` | Node.js for the Stripes install |
| `folio-npm-registry` | string | required, `<npm-registry-url>` | `https` registry for `@folio` packages |
| `yarn-lock-retention-days` | number | required, `1` | Retention of the `yarn.lock` artifact |

## Secrets and variables

All must exist in kitfox-github, where the workflow runs.

| Name | Kind | Description |
|------|------|-------------|
| `EUREKA_CI_APP_KEY` | secret | Eureka CI GitHub App private key |
| `EUREKA_CI_SLACK_BOT_TOKEN` | secret | Slack token for failure notifications |
| `vars.EUREKA_CI_APP_CLIENT_ID` | variable | Eureka CI GitHub App client ID |
| `vars.FAR_URL` | variable | Application registry base URL |
| `vars.GENERAL_SLACK_NOTIF_CHANNEL` | variable | General Slack channel; empty disables the message |

`SLACK_NOTIF_CHANNEL` is read from platform-lsp repository variables, but only shown in the run summary: the failure
message goes to the general channel alone.

## Permissions and tokens

The kitfox-github `github.token` has `contents: read` (artifacts only); `build-stripes` drops it to `permissions: {}`.
Every access to platform-lsp uses a GitHub App token minted per job with client-id `vars.EUREKA_CI_APP_CLIENT_ID`,
secret `EUREKA_CI_APP_KEY`, `owner: folio-org`, `repositories: platform-lsp`:

| Job | App token permissions |
|-----|-----------------------|
| `pre-check` | `permission-contents: read`, `permission-pull-requests: read` |
| `create-check-run`, `validate-platform`, `finalize-check-run` | `permission-checks: write` |
| `notify` | `permission-actions-variables: read` |
| `build-stripes` | none |

Checkouts of platform-lsp pass no token and set `persist-credentials: false`.

## Configuration

`pre-check` reads platform-lsp `master`:

```yaml
update_config:
  enabled: true
  update_branch_format: <prefix>/{0}
  labels: [<label>]              # required on the PR, otherwise the check is skipped

branches:
  - <release-branch>:
      enabled: true
      need_pr: true              # branches with need_pr other than true are skipped
```

Real values: [platform-lsp update-config.yml](https://github.com/folio-org/platform-lsp/blob/master/.github/update-config.yml);
schema: [Update Configuration Schema](../update-config.md).

## Design notes

- The check run name `eureka-ci/release-platform-validation` is required by the platform-lsp branch rulesets, which pin
  it to the Eureka CI App. It must be created and updated with an App token: the kitfox-github `github.token` cannot
  write to platform-lsp, and a check from another app would never satisfy the rule.
- Only the app that created a check run can update it, so each job that writes it mints its own App token.
- The Stripes install runs untrusted PR content, so `build-stripes` gets `permissions: {}`, no secrets, no App token,
  and `yarn install --ignore-scripts`.
- The check never concludes `neutral` (it would pass a required check); anything short of both stages passing is
  `failure`, with a **Re-run Checks** button.
- Inputs are validated by pattern before anything else; a failure there creates no check run and sends no Slack
  message. Values reach scripts through `env`.
- A PR whose head is not the configured update branch is still fully validated; only branches outside the config,
  `need_pr: false` branches and PRs missing the required labels are skipped (no check run).
- Merge groups have no PR number, so they are covered by [Platform Merge Queue Check](platform-merge-queue-check.md).

## Related

- [Platform Merge Queue Check](platform-merge-queue-check.md)
- [Platform Release Update Flow](platform-release-update-flow.md)
- [Platform Post-Merge Flow](platform-post-merge-flow.md)
- [Branch Ruleset Automation](../branch-ruleset-automation.md)
- [Update Configuration Schema](../update-config.md)
