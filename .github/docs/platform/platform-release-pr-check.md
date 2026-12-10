# Platform Release PR Check Workflow

**Workflow**: [`platform-release-pr-check.yml`](../../workflows/platform-release-pr-check.yml)
**Runs in**: `folio-org/kitfox-github`
**Validates**: pull requests in `folio-org/platform-lsp`

## Purpose

Validates platform release pull requests by verifying platform descriptors, dependencies, and Stripes UI compilation. Publishes the `eureka-ci/release-platform-validation` check run on the platform-lsp commit with detailed results and sends Slack notifications.

## Triggers

- **workflow_dispatch**: the only declared trigger.
- Automated in practice via the Eureka CI GitHub App webhook listener. It dispatches this workflow in
  `folio-org/kitfox-github` for these events on `folio-org/platform-lsp`:
  - `pull_request`: opened, reopened, synchronize, ready_for_review
  - `check_suite`: requested, rerequested
  - `check_run`: requested_action (the **Re-run Checks** button)
- The mappings live in
  [`gh-app-webhook-listener/terraform/environments/github_events_config.json`](../../../gh-app-webhook-listener/terraform/environments/github_events_config.json).

## Workflow Inputs

| Input | Type | Default | Required | Description |
|-------|------|---------|----------|-------------|
| `repo_owner` | string | `folio-org` | Yes | Repository owner |
| `repo_name` | string | `platform-lsp` | Yes | Repository name |
| `pr_number` | string | - | Yes | Pull request number |
| `head_sha` | string | - | Yes | Head commit SHA |
| `node-version` | string | `22` | Yes | Node.js version for Stripes build |
| `folio-npm-registry` | string | `https://repository.folio.org/repository/npm-folio/` | Yes | FOLIO NPM registry URL |
| `yarn-lock-retention-days` | number | `1` | Yes | Artifact retention period |

`pr_number` being required is why this workflow cannot serve a `merge_group` event: that mapping carries no
pull request number.

### Input Validation

The first step of `pre-check` validates every input and fails the run on a mismatch:

- `repo_owner`/`repo_name` must be `folio-org`/`platform-lsp`; no other repository is handled
- `pr_number` must be numeric
- `head_sha` must be a full 40-character commit SHA
- `node-version` may contain only letters, digits and `.*/_-`
- `folio-npm-registry` must be an `https` URL
- `yarn-lock-retention-days` must be numeric

When input validation fails, no check run is created and no Slack notification is sent.

## Job Flow

```mermaid
flowchart TD
    A[pre-check] --> B[create-check-run]
    A --> C[validate-platform]
    A --> D[build-stripes]
    
    B --> C
    B --> D
    B --> E[finalize-check-run]
    
    C --> D
    C --> E
    D --> E
    
    E --> F[notify]
    
    A --> G[summarize]
    C --> G
    D --> G
    F --> G
    
    style A fill:#e1f5ff
    style B fill:#fff4e1
    style C fill:#ffe1f5
    style D fill:#ffe1f5
    style E fill:#fff4e1
    style F fill:#e1ffe1
    style G fill:#f0f0f0
```

## Jobs

### pre-check
**Responsibility**: Validate inputs, PR existence, commit membership, and release configuration.

Mints an App token with `contents: read` and `pull-requests: read` on platform-lsp. It uses the token to read
the PR, check that `head_sha` belongs to it, and read `.github/update-config.yml` from platform-lsp `master`.

**Outputs**:
- `inputs_valid`: `true` when input validation passed
- `validation_status`: Configuration validation result (`success`, `skipped`)
- `validation_message`: Human-readable validation message
- `is_update_pr`: `true` when the PR head is the configured update branch
- `head_branch`: PR head branch name
- `base_branch`: PR base branch name

**Skip Conditions**:
- Configuration file (`.github/update-config.yml`) not found
- Release scanning disabled in configuration
- Target branch not listed under `branches`
- Target branch has `need_pr` other than `true`
- Required PR labels missing

A PR whose head is not the configured update branch passes with `Non-update PR - validation skipped`.

---

### create-check-run
**Responsibility**: Initialize GitHub check run and upload platform descriptor artifact.

**Outputs**:
- `check_run_id`: GitHub check run identifier

**Actions**:
- Sparse-checks out only `platform-descriptor.json` from `folio-org/platform-lsp` at `head_sha`, without persisted credentials
- Uploads `platform-descriptor.json` as artifact (1-day retention)
- Mints an App token with `checks: write` on platform-lsp
- Creates check run named `eureka-ci/release-platform-validation` on the platform-lsp commit, published as the Eureka CI App

---

### validate-platform
**Responsibility**: Validate platform descriptors and dependencies using a composite action.

**Outputs**:
- `validation_passed`: Boolean validation result
- `failure_reason`: Error message on failure

**Composite Action**: [`platform/validate-platform`](../../actions/platform/validate-platform/README.md), called with `far_url: vars.FAR_URL`

Mints an App token with `checks: write` to post interim check run updates: `Step 1/2` before validation and,
when validation passes, `Step 2/2: Compiling stripes (UI)`.

---

### build-stripes
**Responsibility**: Compile Stripes UI with FOLIO dependencies.

The job runs untrusted PR content (`package.json`, `yarn.lock`), so it is isolated:
- `permissions: {}`: the job token has no permissions
- No secrets and no App token
- Checkout of `folio-org/platform-lsp` at `head_sha` with `persist-credentials: false`
- `yarn install --ignore-scripts`, so package lifecycle scripts do not run

**Steps**:
1. Install Node.js (version from input)
2. Configure FOLIO NPM registry
3. Install dependencies via Yarn (`--frozen-lockfile` when `yarn.lock` exists)
4. List installed FOLIO packages
5. Upload `yarn.lock` artifact

**Note**: Linting is currently disabled pending platform stability.

---

### finalize-check-run
**Responsibility**: Update GitHub check run with final status and results.

Mints its own App token with `checks: write` first, like every job that writes the check run.

**Conclusion Logic**:
- `failure`: Validation or build failed, the build was cancelled, or a step produced no result
- `success`: Both validation and build passed

The check never concludes as `neutral`: GitHub treats it as passing a required check. Every check run update retries up to 5 times, 404 included, because GitHub can answer 404 for a check run in the first seconds after it is created; the interim status updates do not fail their job. A failed check run offers a **Re-run Checks** button.

**Output Sections**:
- Configuration check status
- Platform validation results
- Stripes compilation status
- Workflow run details

---

### notify
**Responsibility**: Send Slack notifications on failure.

Runs only when inputs were valid and a job failed: `pre-check`, `validate-platform` or `build-stripes`.

**Channels**:
- **General Channel**: kitfox-github variable `GENERAL_SLACK_NOTIF_CHANNEL` _(optional)_. This is the only channel the message is sent to.
- **Team Channel**: platform-lsp repository variable `SLACK_NOTIF_CHANNEL`, read with an App token that has `actions-variables: read`. It is only reported in the summary; no message is sent to it.

**Message Content**:
- Repository and PR information
- Release and update branches
- Validation and build status
- Failure reason (if applicable)

**Required Secret**: `EUREKA_CI_SLACK_BOT_TOKEN`

---

### summarize
**Responsibility**: Generate workflow summary in GitHub Actions UI.

**Runs**: Always (regardless of previous job failures)

**Summary Sections**:
- Pre-check status
- Platform validation status
- Stripes build status
- Notification delivery status

## Configuration Requirements

### platform-lsp Repository File
[`.github/update-config.yml`](https://github.com/folio-org/platform-lsp/blob/master/.github/update-config.yml)
must exist on platform-lsp `master`, in the schema `get-update-config` parses:

```yaml
update_config:
  enabled: true
  update_branch_format: version-update/{0}
  labels:
    - version-update
  ruleset:
    enabled: true
    required_checks:
      - context: "eureka-ci/release-platform-validation"

branches:
  - snapshot:
      enabled: true
      need_pr: false
  - R1-2026:
      enabled: true
      need_pr: true
      ruleset:
        enabled: true
```

`branches` is a list of single-key maps, one per branch. The workflow skips a branch that is absent from it,
and skips any branch whose `need_pr` is not `true`.

The `ruleset` block is what makes this check *required*: `branch-ruleset-automation.yml` turns it into a
GitHub branch ruleset naming `eureka-ci/release-platform-validation` as a required status check. See
[Update Configuration Schema](../update-config.md) for the full schema.

### kitfox-github Variables
| Variable | Purpose | Required |
|----------|---------|----------|
| `EUREKA_CI_APP_CLIENT_ID` | Eureka CI GitHub App client ID, used to mint App tokens | Yes |
| `FAR_URL` | FOLIO Artifact Repository URL | Yes |
| `GENERAL_SLACK_NOTIF_CHANNEL` | General Slack channel ID | No |

### kitfox-github Secrets
| Secret | Purpose | Required |
|--------|---------|----------|
| `EUREKA_CI_APP_KEY` | Eureka CI GitHub App private key | Yes |
| `EUREKA_CI_SLACK_BOT_TOKEN` | Slack bot OAuth token | Only if notifications enabled |

### platform-lsp Variables
| Variable | Purpose | Required |
|----------|---------|----------|
| `SLACK_NOTIF_CHANNEL` | Team Slack channel ID, reported in the summary | No |

## Check Run Identity

The check run is created and updated with an **Eureka CI App installation token**, not `GITHUB_TOKEN`. This is
required, not stylistic: the workflow runs in kitfox-github, so its `GITHUB_TOKEN` cannot write to
platform-lsp. The branch ruleset also pins each required check to the Eureka CI App `integration_id`. A check
run published by another app would never satisfy the rule and the PR would sit on "Expected — waiting for
status to be reported".

A check run can only be updated by the app that created it, so all three jobs that write it —
`create-check-run`, `validate-platform`, `finalize-check-run` — mint their own App token.

## Permissions

```yaml
permissions:
  contents: read
```

This applies to the kitfox-github `GITHUB_TOKEN` and covers only workflow-level operations such as artifacts.
`build-stripes` overrides it with `permissions: {}`.

Every access to platform-lsp goes through an App token minted per job with `owner: folio-org` and
`repositories: platform-lsp`, with only the permission that job needs:

| Job | App token permissions |
|-----|-----------------------|
| `pre-check` | `contents: read`, `pull-requests: read` |
| `create-check-run` | `checks: write` |
| `validate-platform` | `checks: write` |
| `finalize-check-run` | `checks: write` |
| `notify` | `actions-variables: read` |
| `build-stripes` | none |

The platform-lsp checkouts pass no App token. They rely on platform-lsp being public, and
`persist-credentials: false` keeps any token out of the workspace.

## Usage Example

### Manual Trigger
```bash
gh workflow run platform-release-pr-check.yml \
  --repo folio-org/kitfox-github \
  -f pr_number=123 \
  -f head_sha=<full 40-character commit SHA>
```

### Automated Trigger
The webhook listener dispatches the same workflow with the same inputs when a platform-lsp PR is opened,
reopened, synchronized or marked ready for review, on `check_suite` requests, and when **Re-run Checks** is
clicked on a failed check run.

## Artifacts

| Name | Content | Retention |
|------|---------|-----------|
| `platform-descriptor` | `platform-descriptor.json` | 1 day |
| `yarn.lock` | Dependency lock file | Configurable (default: 1 day) |

Artifacts are stored on the kitfox-github workflow run.

## Exit Codes

- **Success**: All validations and builds passed
- **Failure**: Input validation failed, platform validation failed, build failed or cancelled, or the workflow did not complete

## Related Documentation

- [Composite Action: validate-platform](../../actions/platform/validate-platform/README.md)
- [Merge Queue Check](platform-merge-queue-check.md) — the same check name for merge groups
- [Post-Merge Flow](platform-post-merge-flow.md) — runs after the PR is merged
- [platform-lsp configuration](https://github.com/folio-org/platform-lsp/blob/master/.github/update-config.yml) — platform-lsp's `update-config.yml`
- [Update Configuration Schema](../update-config.md) — the schema that file follows
- [Branch Ruleset Automation](../branch-ruleset-automation.md) — how the required check becomes required
- [Platform CI Overview](README.md)
