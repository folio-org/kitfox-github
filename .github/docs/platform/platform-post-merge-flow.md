# Platform Post-Merge Flow Workflow

**Workflow**: [`platform-post-merge-flow.yml`](../../workflows/platform-post-merge-flow.yml)
**Runs in**: `folio-org/kitfox-github`
**Acts on**: pull requests and branches in `folio-org/platform-lsp`

## Purpose

Deletes the update branch of a merged platform update pull request. The workflow does not publish anything to FAR
and does not create a GitHub release.

## Triggers

- **workflow_dispatch**: the only declared trigger.
- Automated in practice via the Eureka CI GitHub App webhook listener. It dispatches this workflow in
  `folio-org/kitfox-github` for `pull_request` `closed` events on `folio-org/platform-lsp`. The mapping lives in
  [`gh-app-webhook-listener/terraform/environments/github_events_config.json`](../../../gh-app-webhook-listener/terraform/environments/github_events_config.json).

## Workflow Inputs

| Input | Type | Default | Required | Description |
|-------|------|---------|----------|-------------|
| `repo_owner` | string | - | Yes | Repository owner |
| `repo_name` | string | - | Yes | Repository name |
| `pr_number` | string | - | Yes | Pull request number |
| `head_sha` | string | - | Yes | Head commit SHA of the pull request |
| `base_branch` | string | `''` | No | Base branch the pull request was merged into; the base branch read from the pull request takes precedence |
| `merged` | string | `false` | No | `true` when the pull request was merged |

### Input Validation

The first step of `pre-check` validates the inputs and fails the run on a mismatch:

- `repo_owner`/`repo_name` must be `folio-org`/`platform-lsp`; no other repository is handled
- `pr_number` must be numeric
- `head_sha` must be a full 40-character commit SHA
- A non-empty `base_branch` may contain only letters, digits and `._/-`, must not contain `..` and must not start
  with `-`
- `merged` must be `true` or `false`

When input validation fails, no Slack notification is sent.

## Job Flow

```mermaid
flowchart TD
    A[pre-check] --> B[cleanup-branch]
    A --> C[notify]
    B --> C
    A --> D[summarize]
    B --> D
    C --> D

    style A fill:#e1f5ff
    style B fill:#ffe1f5
    style C fill:#e1ffe1
    style D fill:#f0f0f0
```

## Jobs

### pre-check
**Responsibility**: Decide whether the closed pull request is a merged platform update pull request.

For a merged pull request, mints an App token with `contents: read` and `pull-requests: read` on platform-lsp. It
uses the token to read the pull request and `.github/update-config.yml` from platform-lsp `master`.

**Outputs**:
- `inputs_valid`: `true` when input validation passed
- `should_process`: `true` when the branch cleanup runs
- `skip_reason`: Why the pull request is skipped
- `base_branch`: Pull request base branch
- `head_branch`: Pull request head branch
- `pr_head_sha`: Current head commit of the pull request

**Skip Conditions** (the run completes as a success):
- The pull request was closed without merging
- Configuration file (`.github/update-config.yml`) not found on `master`
- Updates disabled in configuration
- Base branch not listed under `branches`
- Base branch has `need_pr` other than `true`
- Head branch is not the update branch of the base branch (`update_branch_format`, e.g. `version-update/R1-2026`
  for `R1-2026`)

**Composite Actions**:
- `folio-org/kitfox-github/.github/actions/get-pr-info@master`
- `folio-org/kitfox-github/.github/actions/get-update-config@master`

---

### cleanup-branch
**Responsibility**: Delete the merged update branch in platform-lsp.

Mints an App token with `contents: write` on platform-lsp; this is the only write access in the workflow.

**Outputs**:
- `deleted`: `true`, `already_deleted`, `skipped` or `false`
- `failure_reason`: Error message on failure

**Logic**:
- The branch no longer exists: `already_deleted`, no failure
- The branch tip differs from the merged head commit: `skipped`, the branch is kept. The release update flow
  reuses the update branch, so a newer update pull request may already be on it.
- Otherwise the branch is deleted: `true`; a failed delete sets `false` and fails the job

---

### notify
**Responsibility**: Send Slack notifications to configured channels.

**Runs**: When inputs were valid and the pull request was processed, or when `pre-check` failed

**Channels**:
- **Team Channel**: platform-lsp repository variable `SLACK_NOTIF_CHANNEL` _(optional)_, read with an App token
  that has `actions-variables: read`
- **General Channel**: kitfox-github variable `GENERAL_SLACK_NOTIF_CHANNEL` _(optional)_

**Message Content**:
- Release branch and pull request
- Branch cleanup result
- Failure reason (if applicable)

**Required Secret**: `EUREKA_CI_SLACK_BOT_TOKEN`

---

### summarize
**Responsibility**: Generate workflow summary in GitHub Actions UI.

**Runs**: Always (regardless of previous job failures)

**Summary Sections**:
- Pull request and head commit
- Pre-check status or skip reason
- Branch cleanup result

## Configuration Requirements

### platform-lsp Repository File
[`.github/update-config.yml`](https://github.com/folio-org/platform-lsp/blob/master/.github/update-config.yml)
on platform-lsp `master`, the same file the platform-lsp `release-scan.yml` and `platform-release-pr-check.yml` read:

```yaml
update_config:
  enabled: true
  update_branch_format: version-update/{0}

branches:
  - snapshot:
      enabled: true
      need_pr: false
  - R1-2026:
      enabled: true
      need_pr: true
```

Only branches with `need_pr: true` get update pull requests, so only their update branches are cleaned up.

### kitfox-github Variables
| Variable | Purpose | Required |
|----------|---------|----------|
| `EUREKA_CI_APP_CLIENT_ID` | Eureka CI GitHub App client ID, used to mint App tokens | Yes |
| `GENERAL_SLACK_NOTIF_CHANNEL` | General Slack channel ID | No |

### kitfox-github Secrets
| Secret | Purpose | Required |
|--------|---------|----------|
| `EUREKA_CI_APP_KEY` | Eureka CI GitHub App private key | Yes |
| `EUREKA_CI_SLACK_BOT_TOKEN` | Slack bot OAuth token | Only if notifications enabled |

### platform-lsp Variables
| Variable | Purpose | Required |
|----------|---------|----------|
| `SLACK_NOTIF_CHANNEL` | Team Slack channel ID | No |

## Permissions

```yaml
permissions:
  contents: read
```

This applies to the kitfox-github `GITHUB_TOKEN`, which cannot write to platform-lsp. Every platform-lsp call
uses an Eureka CI GitHub App installation token minted per job with `owner: folio-org` and
`repositories: platform-lsp`, with only the permission that job needs:

| Job | App token permissions |
|-----|-----------------------|
| `pre-check` | `contents: read`, `pull-requests: read` |
| `cleanup-branch` | `contents: write` (branch deletion) |
| `notify` | `actions-variables: read` |

## Usage Example

### Manual Trigger
```bash
gh workflow run platform-post-merge-flow.yml \
  --repo folio-org/kitfox-github \
  -f repo_owner=folio-org \
  -f repo_name=platform-lsp \
  -f pr_number=123 \
  -f head_sha=<full 40-character commit SHA> \
  -f merged=true
```

### Automated Trigger
The webhook listener dispatches the same workflow with the same inputs, plus `base_branch`, when a pull request is
closed. Re-running a run is safe: a deleted branch is reported as `already_deleted`.

## Related Documentation

- [Platform Release Update Flow](platform-release-update-flow.md) — creates and updates the update branch and its pull request
- [Platform Release PR Check](platform-release-pr-check.md) — validates the update pull request before the merge
- [Platform Merge Queue Check](platform-merge-queue-check.md) — validates the merge group
- [platform-lsp configuration](https://github.com/folio-org/platform-lsp/blob/master/.github/update-config.yml) — platform-lsp's `update-config.yml`
- [Update Configuration Schema](../update-config.md) — the schema that file follows
- [Platform CI Overview](README.md)
