# Post-Update Flow Workflow

**Workflow**: `post-update-flow.yml` (formerly `post-merge-flow.yml`)
**Purpose**: Runs after an application update lands on a branch: publishes the descriptor to FAR, cleans up the update
branch and creates a release, as the branch's `update-config.yml` entry allows
**Type**: `workflow_dispatch`, dispatched by the webhook listener

## Overview

An application update reaches a branch in one of two ways, and the workflow has a mode for each:

| Mode | Trigger (webhook listener) | Branches | Steps |
|------|----------------------------|----------|-------|
| **PR** | `pull_request` `closed` in an `app-*` repository; `pr_number` is set | `need_pr: true` | publish → delete the update branch → release |
| **push** | `push` that changes `application.lock.json` in an `app-*` repository; `pr_number` is empty | `need_pr: false` | publish → release |

The listener does not filter branches: the workflow reads the application's `update-config.yml` and decides.

- A branch that is not enabled in the configuration (for example a feature branch) is skipped.
- In push mode a `need_pr: true` branch is skipped too: merging its update PR also pushes `application.lock.json`,
  and the PR-mode run of that merge handles it.
- `publish: false` skips publishing, and with it the release.
- `release: false` skips the release.
- A `SNAPSHOT` version is published but never released.

The FAR write header lives only in `kitfox-github`, so application repositories never publish themselves:
`application-update-flow.yml` validates and commits the descriptor, and this workflow publishes it.

## Workflow Interface

### Inputs

| Input        | Description                                                         | Required | Type   | Default   |
|--------------|---------------------------------------------------------------------|----------|--------|-----------|
| `repo_owner` | Repository owner; must be `folio-org`                               | Yes      | string | -         |
| `repo_name`  | Repository name; must be `app-*`                                    | Yes      | string | -         |
| `branch`     | Branch the update landed on: the PR base branch or the pushed branch | Yes      | string | -         |
| `head_sha`   | PR head commit (PR mode) or pushed commit (push mode), full SHA     | Yes      | string | -         |
| `pr_number`  | Pull request number; empty selects push mode                        | No       | string | `''`      |
| `merged`     | Whether the PR was merged (`true`/`false`); PR mode only            | No       | string | `'false'` |

### Permissions

| Permission | Level | Purpose                                                        |
|------------|-------|----------------------------------------------------------------|
| `contents` | read  | Read the public application repository (PR, config, descriptor) |

### Secrets

| Secret                      | Description                                                   | Required |
|-----------------------------|---------------------------------------------------------------|----------|
| `EUREKA_CI_APP_KEY`         | GitHub App private key: update branch deletion, Slack channel lookup | Yes |
| `FAR_WRITE_TOKEN`           | Value of the FAR write header                                 | Yes      |
| `EUREKA_CI_SLACK_BOT_TOKEN` | Slack bot token for notifications                             | Yes      |

### Variables

| Variable                       | Description                                              | Required |
|--------------------------------|----------------------------------------------------------|----------|
| `EUREKA_CI_APP_CLIENT_ID`      | GitHub App client ID                                     | Yes      |
| `FAR_URL`                      | FOLIO Application Registry URL                           | Yes      |
| `SLACK_NOTIF_CHANNEL`          | Team Slack notification channel (per-repo)               | No       |
| `GENERAL_SLACK_NOTIF_CHANNEL`  | General Slack notification channel (org-level)           | No       |
| `APP_RELEASE_SLACK_CHANNEL`    | Org-wide channel for release announcements (org-level)   | No       |

Runs for the same repository and branch are serialized (`concurrency`).

## Workflow Execution Flow

### 1. Pre-Check
**Job**: `pre-check`

**Steps**:
1. Validate Inputs: owner `folio-org`, repository `app-*`, a plain branch name, a full `head_sha`, a numeric
   `pr_number` or none. Anything else fails before any API call.
2. Determine Mode: PR mode when `pr_number` is set, push mode otherwise. A PR closed without merging is skipped.
3. Get Pull Request Information (PR mode): `pr.base.sha`, `pr.head.sha`, base and head branch via `get-pr-info`.
4. Get Update Configuration from the application's `master` branch via `get-update-config`.
5. Validate Configuration (see below).
6. Resolve Compared Commits: `pr.base.sha` → `pr.head.sha` in PR mode; the parent of `head_sha` → `head_sha` in push
   mode. When `application.lock.json` is added by the compared commits (the first update of the repository or the
   branch), the compare step is skipped.
7. Compare with Previous State: `compare-state-files` computes the module diff; on an HTTP error against either SHA
   the step fails loud.
8. Build Release Notes: the diff as an "Updated Modules:" list; empty when no module changed or the compare was
   skipped.

The pre-check reads only public data and uses the workflow's `GITHUB_TOKEN`, not the GitHub App.

**Validation Logic**:
- Skip if the configuration file is not found (a genuine `404` only)
- Skip if updates are disabled
- Skip if the branch is not enabled in `branches`
- PR mode: skip if the branch has `need_pr: false`, or the PR head branch is not the configured `update_branch`
- Push mode: skip if the branch has `need_pr: true` (the run for the merged PR handles it)

> **Note**: "Configuration file not found" means a genuine `404`. A transient GitHub API failure
> (HTTP 429/5xx, network) while reading the config is retried and, if it persists, **fails the
> pre-check** rather than being misread as "not found", so a release is never silently skipped on
> a false negative. See the [get-update-config action](../actions/get-update-config/README.md#troubleshooting).

**Outputs**: `mode`, `should_process`, `skip_reason`, `base_branch` (the branch being processed), `head_branch`
(PR head), `update_branch`, `publish`, `release`, `release_notes`.

### 2. Publish to FAR
**Job**: `publish`

**Condition**: `should_process == 'true'` and `publish` is not `false`.

**Steps**:
1. Checkout `application.lock.json` without a token: the base branch after the merge in PR mode, `head_sha` in push
   mode. The job that holds the FAR write header gets no GitHub App token.
2. Check Existing Descriptor: `application.lock.json` must exist.
3. Get Descriptor ID: fails if the descriptor name is not the repository name or its id is not `name-version`, so a
   repository cannot publish another application's descriptor; marks `SNAPSHOT` versions.
4. Check Descriptor in FAR: `GET /applications/<id>`; an existing descriptor counts as published, so a repeated run is
   harmless.
5. Publish Application Descriptor to FAR: `publish-app-descriptor` with `FAR_WRITE_TOKEN`.

**Outputs**: `publish_status`, `already_published`, `descriptor_url`, `descriptor_id`, `is_snapshot`,
`descriptor_exists`, `failure_reason`.

### 3. Cleanup Update Branch
**Job**: `cleanup-branch`

Deletes the merged update branch. **PR mode only.**

**Condition**: runs after publish regardless of its outcome, only when `should_process == 'true'` and the pre-check
succeeded. If the pre-check fails on a GitHub API error, cleanup is skipped so the update branch is **not** deleted
before the release completes.

The GitHub App token is limited to the repository and `contents: write`. A missing ref is treated as already deleted.

**Outputs**: `deleted` (`true`, `already_deleted`, `skipped`, `false`) and `failure_reason` when `deleted=false`.

### 4. Create Release
**Job**: `release`

Creates a GitHub Release with a git tag and the `application-descriptor.json` asset via
[`release-application-version-flow.yml`](release-application-version-flow.md).

**Condition**: `should_process == 'true'`, `release` is not `false`, the descriptor exists, it is published (now or
before), and the version is not a `SNAPSHOT`.

**Outputs** (from the flow): `release_created`, `release_url`, `tag_name`, `app_version`, `failure_reason`.

### 5. Send Notifications
**Job**: `notify`

**Condition**:
- PR mode: whenever the run was processed, as before;
- push mode: only when publishing failed or a release was created, so routine snapshot commits do not post to Slack;
- either mode: when the pre-check failed.

**Channels**:
- `SLACK_NOTIF_CHANNEL` (per-repo): team summary message
- `GENERAL_SLACK_NOTIF_CHANNEL` (org-level): general summary message
- `APP_RELEASE_SLACK_CHANNEL` (org-level): release announcement, sent **only when `release_created == 'true'`**

**Summary Message Format** (team and general channels):
```
*app-acquisitions post-update completed/failed #42*

Branch: R2-2025
PR Number: #97            (push mode: Trigger: Direct commit)
Descriptor ID: app-acquisitions-2.0.5
Commit: ee30528...
Branch Cleanup: Deleted   (PR mode only)
Release: v2.0.5
Descriptor URL: <link>
```

**Color Coding**:
- Green: the pre-check succeeded, publish succeeded or was skipped by configuration, and branch cleanup did not fail
- Red: publish failed, branch cleanup returned `false`, **or the pre-check failed on a GitHub API error**

When the pre-check fails, the message's *Failure Reason* reads: "A GitHub API error occurred during pre-check, so the
release was NOT performed. Please re-trigger the workflow."

### 6. Workflow Summary
**Job**: `summarize`

1. Post-Update Summary: repository, branch, PR or direct commit, commit
2. Pre-Check Status: mode, or the skip reason, or the GitHub-API-error guidance
3. Publication Status: descriptor id, published now or already published, or skipped by configuration
4. Release Status: tag and version, or why the release was skipped (configuration, `SNAPSHOT`, failure)
5. Notification Status

## Configuration Requirements

`.github/update-config.yml` on the application's `master` branch:

```yaml
update_config:
  enabled: true
  update_branch_format: version-update/{0}

branches:
  - snapshot:
      enabled: true
      need_pr: false   # push mode: published on every commit of application.lock.json
  - R1-2026:
      enabled: true
      need_pr: true    # PR mode: published, cleaned up and released after the update PR is merged
      # publish: false # skip FAR publishing (and the release)
      # release: false # publish without a GitHub Release
```

## Troubleshooting

**Run skipped**: the summary shows the reason. Check that the branch is enabled in `update-config.yml`, that a PR was
merged (not just closed) and came from the configured `update_branch`, and that a push-mode run is not for a
`need_pr: true` branch.

**Descriptor not published**: check that `application.lock.json` exists at the processed commit, that `FAR_URL` and
`FAR_WRITE_TOKEN` are set, and the publish job log.

**Branch not deleted**: check whether it was already deleted, and the cleanup job log.

**Run manually**:
```bash
# PR mode
gh workflow run post-update-flow.yml --repo folio-org/kitfox-github \
  -f repo_owner=folio-org -f repo_name=app-acquisitions \
  -f branch=R1-2026 -f pr_number=97 -f head_sha=<pr head sha> -f merged=true

# push mode
gh workflow run post-update-flow.yml --repo folio-org/kitfox-github \
  -f repo_owner=folio-org -f repo_name=app-acquisitions \
  -f branch=snapshot -f head_sha=<commit sha>
```

## Related Documentation

- **[Application Update Flow](application-update-flow.md)**: Generates, validates and commits the descriptor
- **[PR Check](pr-check.md)**: Validation for pull requests
- **[Merge Queue Check](merge-queue-check.md)**: Validation for merge queue commits
- **[Release Application Version Flow](release-application-version-flow.md)**: GitHub Release creation
- **[Publish App Descriptor Action](../actions/publish-app-descriptor/README.md)**: FAR publishing
