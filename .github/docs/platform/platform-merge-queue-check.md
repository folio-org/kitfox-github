# Platform Merge Queue Check Workflow

**Workflow**: [`platform-merge-queue-check.yml`](../../workflows/platform-merge-queue-check.yml)
**Runs in**: `folio-org/kitfox-github`
**Validates**: merge groups in `folio-org/platform-lsp`

## Purpose

Validates a merge group of a platform release branch and reports the result as the check run
`eureka-ci/release-platform-validation`, the same context [Platform Release PR Check](platform-release-pr-check.md) reports on the
pull request. The ruleset of the branch requires this one context, so GitHub merges the group when the check
succeeds and removes the pull request from the queue when it fails.

A branch whose configuration carries an enabled `deployment` block is also deployed: the configured Jenkins job
runs against the merge group ref, and its result is part of the same check. On `snapshot` this makes the nightly
environment deployment the gate for the update PR.

Only a merge group that changes the platform is deployed: one of the files matched by `DEPLOY_PATHS_REGEX`
(`platform-descriptor.json`, `package.json`, `yarn.lock`, `stripes.*.js`). Any other merge group, for example one
that changes only `platform-descriptor.template.json` or the CI files, is validated and built but not deployed.

## Triggers

- **workflow_dispatch**: the only declared trigger.
- Automated in practice via the Eureka CI GitHub App webhook listener. It dispatches this workflow in
  `folio-org/kitfox-github` for `merge_group` `checks_requested` events on `folio-org/platform-lsp`. The mapping
  lives in
  [`gh-app-webhook-listener/terraform/environments/github_events_config.json`](../../../gh-app-webhook-listener/terraform/environments/github_events_config.json).

## Workflow Inputs

| Input | Type | Default | Required | Description |
|-------|------|---------|----------|-------------|
| `repo_owner` | string | - | Yes | Repository owner |
| `repo_name` | string | - | Yes | Repository name |
| `head_sha` | string | - | Yes | Head commit SHA of the merge group |
| `base_branch` | string | - | Yes | Target branch of the merge group |
| `head_branch` | string | `''` | No | Merge group ref without `refs/heads/`, e.g. `gh-readonly-queue/R1-2026/pr-123-<base sha>`; the pull request number is taken from it |

### Input Validation

The first step of `create-check-run` validates the inputs and fails the run on a mismatch:

- `repo_owner`/`repo_name` must be `folio-org`/`platform-lsp`; no other repository is handled
- `head_sha` must be a full 40-character commit SHA
- `base_branch` and a non-empty `head_branch` may contain only letters, digits and `._/-`, must not contain `..`
  and must not start with `-`

When input validation fails, no check run is created and no Slack notification is sent.

## Job Flow

```mermaid
flowchart TD
    A[create-check-run] --> B[pre-check]
    B --> C[validate-platform]
    C --> D[build-stripes]
    D --> H[deploy]
    A --> E[finalize-check-run]
    B --> E
    C --> E
    D --> E
    H --> E
    E --> F[notify]
    E --> G[summarize]
    F --> G

    style A fill:#e1f5ff
    style B fill:#e1f5ff
    style C fill:#ffe1f5
    style D fill:#ffe1f5
    style H fill:#ffe1f5
    style E fill:#fff4e1
    style F fill:#e1ffe1
    style G fill:#f0f0f0
```

## Jobs

### create-check-run
**Responsibility**: Validate the inputs, then create the check run `eureka-ci/release-platform-validation` on the
platform-lsp `head_sha` with status `in_progress`, before any configuration is read. The App token is minted
with `checks: write` on platform-lsp.

**Outputs**:
- `inputs_valid`: `true` when input validation passed
- `check_run_id`: ID of the created check run
- `pr_number`: Pull request number parsed from `head_branch`, empty if it does not match

---

### pre-check
**Responsibility**: Read the update configuration and decide whether the target branch is validated through the
merge queue.

Mints an App token with `contents: read` on platform-lsp. It uses the token to read `.github/update-config.yml`
from platform-lsp `master` and, with a deployment configured, to call the compare API.

**Outputs**:
- `status`: `success`, `not_configured` or `misconfigured`
- `message`: Validation message
- `branch_entry`: The target branch's entry from `get-update-config` `branch_config`, as compact JSON
- `deployment_enabled`: `true` when the branch's `deployment.enabled` is `true` and the merge group changes a
  platform file
- `deployment`: The branch's resolved `deployment` block, as compact JSON
- `deployment_note`: Why a configured deployment is skipped, empty otherwise
- `deploy_job_timeout`: `deployment.timeout_minutes` plus 10, the `timeout-minutes` of the `deploy` job
- `step_total`: Number of steps reported in the check run (2, or 3 with a deployment)

**Not configured** (the check run concludes as `failure`):
- Configuration file (`.github/update-config.yml`) not found on `master`
- Updates disabled in configuration
- Target branch not listed under `branches`, or disabled
- Target branch has `need_pr` other than `true`

**Misconfigured** (deployment enabled; the check run concludes as `failure` before anything is validated):
- `deployment.jenkins_job` or `deployment.ref_parameter` is not set
- `deployment.timeout_minutes` plus 10 is not below `ruleset.merge_queue.check_response_timeout_minutes`
- No `head_branch` was passed, so there is no ref to deploy
- kitfox-github `vars.JENKINS_URL`, `secrets.JENKINS_USER` or `secrets.JENKINS_API_TOKEN` is not set
- `head_branch` does not end with the base commit (`pr-<n>-<base sha>`), or the changed files between the base
  commit and `head_sha` cannot be read from the compare API

**Changed files**: with a deployment configured, the job compares the base commit taken from `head_branch` with
`head_sha`. When no changed file matches `DEPLOY_PATHS_REGEX`, `deployment_enabled` becomes `false` and
`deployment_note` explains why; the changed files are listed in a notice.

On `success` the job sparse-checks out only `platform-descriptor.json` from `folio-org/platform-lsp` at
`head_sha`, without persisted credentials, and uploads it as the `platform-descriptor` artifact.

**Composite Actions**:
- `folio-org/kitfox-github/.github/actions/get-update-config@master`

---

### validate-platform
**Responsibility**: Validate the platform descriptor and the dependencies of its applications against FAR.

**Runs**: When `pre-check` reports `success`

**Outputs**:
- `validation_passed`: `true` when validation passed
- `failure_reason`: Error message on failure

Mints an App token with `checks: write` to post the interim check run updates.

**Composite Actions**:
- [`platform/validate-platform`](../../actions/platform/validate-platform/README.md), called with
  `far_url: vars.FAR_URL`

---

### build-stripes
**Responsibility**: Install the UI dependencies of the merge group commit with Node 22 and the FOLIO npm registry
(`yarn install --frozen-lockfile` when `yarn.lock` exists). A `yarn.lock` that does not match `package.json`
fails the install.

**Runs**: When `validate-platform` passed

The job runs untrusted merge group content (`package.json`, `yarn.lock`), so it is isolated:
- `permissions: {}`: the job token has no permissions
- No secrets and no App token
- Checkout of `folio-org/platform-lsp` at `head_sha` with `persist-credentials: false`
- `yarn install --ignore-scripts`, so package lifecycle scripts do not run

---

### deploy
**Responsibility**: Trigger the branch's `deployment.jenkins_job` with `deployment.ref_parameter` set to
`head_branch`, the immutable merge group ref, and wait for the build to finish.

Jenkins is reached with kitfox-github `vars.JENKINS_URL`, `secrets.JENKINS_USER` and `secrets.JENKINS_API_TOKEN`.
The job also mints an App token with `checks: write` for the `Deploying` check run update.

**Runs**: When `build-stripes` succeeded and `deployment_enabled` is `true`, i.e. a deployment is configured and
the merge group changes a platform file

**Timeouts**: three layers, innermost first, so the check always reports a real conclusion:

| Layer | Value on `snapshot` | On expiry |
|-------|---------------------|-----------|
| `deployment.timeout_minutes` (polling loop) | 280 | The Jenkins build is stopped and the check concludes as `failure` |
| Job `timeout-minutes` (`timeout_minutes` + 10) | 290 | The job is cancelled and the check concludes as `failure` |
| `ruleset.merge_queue.check_response_timeout_minutes` | 300 | GitHub removes the entry from the queue |

`pre-check` rejects a configuration where the second layer is not below the third.

**Waiting**: the wait is synchronous. The job holds its runner for the whole build, and the check run stays
`in_progress` until `deploy` finishes, because `finalize-check-run` needs it.

**Dequeue during a deployment**: this workflow does not watch for the merge group being destroyed (a manual
dequeue, or the queue invalidating the entry). The build carries on and the environment ends up deployed from a
ref that will not merge. To take a pull request out of the queue while it deploys, cancel this run, then open
the Jenkins build linked by the `Jenkins build started` notice of the `Deploy via Jenkins` step and stop it if it
is still running. Cancellation asks the action to stop the build, but the runner may kill the step before that
request goes out.

**Outputs**:
- `result`: `success` or `failure`
- `build_url`: URL of the Jenkins build
- `jenkins_result`: Jenkins build result
- `failure_reason`: Why the deployment failed

**Composite Actions**:
- `folio-org/kitfox-github/.github/actions/trigger-jenkins-job@master`

---

### finalize-check-run
**Responsibility**: Complete the check run. Runs whenever the check run was created. Mints its own App token
with `checks: write`.

**Conclusion**:

| Outcome | Conclusion |
|---------|------------|
| Validation and Stripes build passed, no deployment configured | `success` |
| Validation and Stripes build passed, deployment skipped because no platform file changed | `success` |
| Validation, Stripes build and deployment passed | `success` |
| Target branch not configured | `failure` |
| Deployment misconfigured | `failure` |
| Configuration could not be read | `failure` |
| Validation failed | `failure` |
| Stripes build failed or did not complete | `failure` |
| Deployment failed, timed out or was cancelled | `failure` |
| Another job was cancelled | `cancelled` |

The check never concludes as `neutral` or `skipped`: GitHub treats both as passing a required check.

Every check run update retries up to 5 times, 404 included, because GitHub can answer 404 for a check run in
the first seconds after it is created. The interim status updates (`Validating`, `Compiling`, `Deploying`) do
not fail their job.

**Outputs**:
- `conclusion`: Conclusion of the check run
- `summary`: Summary of the check run

---

### notify
**Responsibility**: Send Slack notifications to configured channels.

**Runs**: Always when inputs were valid, unless the run was cancelled

**Channels**:
- **Team Channel**: platform-lsp repository variable `SLACK_NOTIF_CHANNEL` _(optional)_, read with an App token
  that has `actions-variables: read`
- **General Channel**: kitfox-github variable `GENERAL_SLACK_NOTIF_CHANNEL` _(optional)_

**Message Content**:
- Target branch, pull request and commit
- Jenkins build (if a deployment ran)
- Failure reason (if applicable)

**Required Secret**: `EUREKA_CI_SLACK_BOT_TOKEN`

---

### summarize
**Responsibility**: Generate workflow summary in GitHub Actions UI.

**Runs**: Always (regardless of previous job failures)

**Summary Sections**:
- Target branch, merge group, pull request and commit
- Check run conclusion
- Pre-check, platform validation and Stripes build status
- Deployment result and Jenkins build (if a deployment is configured)
- Notification status

## Configuration Requirements

### platform-lsp Repository File
[`.github/update-config.yml`](https://github.com/folio-org/platform-lsp/blob/master/.github/update-config.yml)
on platform-lsp `master`. The merge queue of a branch comes from its `ruleset` settings:

```yaml
update_config:
  enabled: true
  ruleset:
    enabled: true
    required_checks:
      - context: "eureka-ci/release-platform-validation"
    merge_queue:
      enabled: true

branches:
  - R1-2026:
      enabled: true
      need_pr: true
      ruleset:
        enabled: true
  - snapshot:
      enabled: true
      need_pr: true
      deployment:
        enabled: true
        jenkins_job: "folioScheduledProvisioning/createDailySnapshotEureka"
        ref_parameter: "PLATFORM_BRANCH"
        timeout_minutes: 280
      ruleset:
        enabled: true
        merge_queue:
          check_response_timeout_minutes: 300
          max_entries_to_build: 1
          max_entries_to_merge: 1
```

The `deployment` schema is documented in
[update-config.md](../update-config.md#deployment-configuration).

### kitfox-github Variables
| Variable | Purpose | Required |
|----------|---------|----------|
| `EUREKA_CI_APP_CLIENT_ID` | Eureka CI GitHub App client ID, used to mint App tokens | Yes |
| `FAR_URL` | FAR API base URL | Yes |
| `JENKINS_URL` | Jenkins base URL | Only if a branch has a deployment |
| `GENERAL_SLACK_NOTIF_CHANNEL` | General Slack channel ID | No |

### kitfox-github Secrets
| Secret | Purpose | Required |
|--------|---------|----------|
| `EUREKA_CI_APP_KEY` | Eureka CI GitHub App private key | Yes |
| `EUREKA_CI_SLACK_BOT_TOKEN` | Slack bot OAuth token | Only if notifications enabled |
| `JENKINS_USER` | Jenkins user of the API token | Only if a branch has a deployment |
| `JENKINS_API_TOKEN` | Jenkins API token, limited to building and reading the configured job | Only if a branch has a deployment |

### platform-lsp Variables
| Variable | Purpose | Required |
|----------|---------|----------|
| `SLACK_NOTIF_CHANNEL` | Team Slack channel ID | No |

## Permissions

```yaml
permissions:
  contents: read
```

This applies to the kitfox-github `GITHUB_TOKEN`, which cannot write to platform-lsp. `build-stripes` overrides
it with `permissions: {}`.

Every access to platform-lsp goes through an Eureka CI GitHub App installation token minted per job with
`owner: folio-org` and `repositories: platform-lsp`, with only the permission that job needs. Check runs must use
it anyway: the Checks API accepts only GitHub App tokens, and the ruleset resolves the required check to that App.

| Job | App token permissions |
|-----|-----------------------|
| `create-check-run` | `checks: write` |
| `pre-check` | `contents: read` |
| `validate-platform` | `checks: write` |
| `deploy` | `checks: write` |
| `finalize-check-run` | `checks: write` |
| `notify` | `actions-variables: read` |
| `build-stripes` | none |

## Usage Example

### Manual Trigger
```bash
gh workflow run platform-merge-queue-check.yml \
  --repo folio-org/kitfox-github \
  -f repo_owner=folio-org \
  -f repo_name=platform-lsp \
  -f head_sha=<full 40-character commit SHA> \
  -f base_branch=R1-2026
```

A manual run reports the check run on the platform-lsp `head_sha` like an automated one.

### Automated Trigger
The webhook listener dispatches the same workflow with the same inputs, plus `head_branch`, for every merge group.

## Related Documentation

- [Platform Release PR Check](platform-release-pr-check.md) — reports the same check on the pull request
- [Platform Post-Merge Flow](platform-post-merge-flow.md) — cleans up the update branch after the merge
- [platform-lsp configuration](https://github.com/folio-org/platform-lsp/blob/master/.github/update-config.yml) — platform-lsp's `update-config.yml`
- [Branch Ruleset Automation](../branch-ruleset-automation.md) — provisions the rulesets and merge queues from that file
- [Platform CI Overview](README.md)
