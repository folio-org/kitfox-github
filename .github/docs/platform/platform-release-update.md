# Platform Release Update Workflow

**Reusable workflow for updating individual platform release branches**

The Platform Release Update workflow ([`platform-release-update.yml`](../../workflows/platform-release-update.yml)) is a reusable wrapper that provides a stable interface for triggering platform release branch updates. It delegates the update to the Platform Release Update Flow workflow, then sends Slack notifications and writes the run summary.

It lives in kitfox-github and is called by the platform-lsp [`release-scan.yml`](platform-release-scan.md). It runs in the context of the calling repository (platform-lsp), with that repository's `github.token`.

## 🎯 Purpose

Provides a stable, reusable interface for release branch updates:

- **Clean interface** for upstream workflow orchestration
- **Exposes structured outputs** for result tracking and reporting
- **Enforces concurrency control** to prevent simultaneous updates
- **Sends notifications** to the team and general Slack channels
- **Supports dry-run mode** for safe validation

## 🏗️ Architecture

```mermaid
flowchart LR
    A[Caller Workflow] -->|workflow_call| B[platform-release-update.yml]
    B -->|delegates to| C[platform-release-update-flow.yml]
    C -->|execution results| B
    B -->|outputs| A

    style B fill:#e1f5ff
    style C fill:#fff4e1
    style A fill:#e8f5e9
```

All update logic is in `platform-release-update-flow.yml`. This workflow handles the interface contract, concurrency, notifications and the run summary.

## 📥 Inputs

| Input | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| `release_branch` | string | ✓ | - | Branch to scan (e.g., `R1-2026`, `snapshot`) |
| `update_branch` | string | ✗ | `''` | Update branch; unused when `need_pr` is `false` |
| `need_pr` | boolean | ✗ | `true` | Deliver as a PR; when `false` commit straight to `release_branch` |
| `pre_release` | string | ✗ | `'false'` | Passed to the flow, which validates it as `true`, `false` or `only`; the channel used for resolution is `preRelease` on each template entry |
| `descriptor_build_offset` | string | ✗ | `''` | Offset added to the run number to form the platform build number |
| `yarn_lock_update` | string | ✗ | `'always'` | `yarn.lock` policy: `always`, `on_package_change` or `never` |
| `skip_interface_validation` | boolean | ✗ | `false` | Skip the inline `validate-platform` gate |
| `dry_run` | boolean | ✗ | `false` | Perform dry run without creating PRs |
| `enable_team_notification` | boolean | ✗ | `true` | Send a notification to the team Slack channel |
| `pr_reviewers` | string | ✗ | `''` | Comma-separated reviewers (users or `org/team`) |
| `pr_labels` | string | ✗ | `''` | Comma-separated PR labels |

Input values are validated by the flow workflow. See [Platform Release Update Flow](platform-release-update-flow.md#input-validation).

## 🔑 Secrets and Variables

Secrets are declared explicitly. There is no `secrets: inherit`.

| Secret | Required | Description |
|--------|----------|-------------|
| `DOCKERHUB_USERNAME` | No | Docker Hub username for Eureka component version lookups; passed to the flow |
| `DOCKERHUB_TOKEN` | No | Docker Hub token for Eureka component version lookups; passed to the flow |
| `EUREKA_CI_SLACK_BOT_TOKEN` | No | Slack bot token for notifications; used here only |

| Variable | Description |
|----------|-------------|
| `GENERAL_SLACK_NOTIF_CHANNEL` | General Slack channel. When empty, no general notification is sent. Read from the caller context (platform-lsp) |
| `SLACK_NOTIF_CHANNEL` | Team Slack channel. Looked up at run time through the repository variables API with `github.token`; when it cannot be read, no team notification is sent |
| `FAR_URL` | Used by the flow. See [Platform Release Update Flow](platform-release-update-flow.md) |

## 📤 Outputs

### Execution Status
| Output | Type | Description |
|--------|------|-------------|
| `update_result` | string | Job result (`success`/`failure`/`skipped`) |
| `workflow_status` | string | Overall workflow status |
| `failure_reason` | string | Reason for failure if any |
| `merge_queue_locked` | boolean | Whether the run was skipped because the update PR is in a merge queue |
| `notification_outcome` | string | Outcome of notifications (`success`/`failure`/`skipped`) |

A run skipped this way succeeds. It sends a `skipped` notification, warning-coloured and naming the
branch, the queued PR and its queue entry, and its run summary states the reason.

### Update Information
| Output | Type | Description |
|--------|------|-------------|
| `updated` | boolean | Whether the platform was updated: descriptor or `package.json` UI dependencies |
| `package_updated` | boolean | Whether `package.json` UI dependencies changed; a UI-only change bumps the platform version too |
| `yarn_lock_updated` | boolean | Whether `yarn.lock` changed in this run |
| `commit_sha` | string | SHA of the commit made by this run, if any |
| `new_version` | string | New platform version if updated |
| `updates_cnt` | number | Number of modules/components updated |
| `updates_markdown` | string | Markdown for application and component updates |
| `ui_updates_markdown` | string | Markdown for UI dependency updates |
| `descriptor_diff_json` | string | JSON array of descriptor changes for Slack formatting |
| `package_diff_json` | string | JSON array of `package.json` changes for Slack formatting |
| `not_found_ui_report` | string | JSON object of UI modules not found in `package.json` |

### Pull Request Information
| Output | Type | Description |
|--------|------|-------------|
| `pr_created` | boolean | Whether a PR was created |
| `pr_number` | string | PR number if created or updated |
| `pr_url` | string | URL of the created PR |

## 🚀 Usage

### From Parent Workflow

The caller must grant the write permissions; the reusable workflow defaults to `contents: read`.

```yaml
jobs:
  update-release:
    permissions:
      contents: write
      pull-requests: write
    uses: folio-org/kitfox-github/.github/workflows/platform-release-update.yml@master
    with:
      release_branch: R1-2025
      update_branch: version-update/R1-2025
      dry_run: false
      pr_reviewers: 'folio-org/kitfox,developer1'
      pr_labels: 'automated-update,release'
    secrets:
      DOCKERHUB_USERNAME: ${{ secrets.DOCKERHUB_USERNAME }}
      DOCKERHUB_TOKEN: ${{ secrets.DOCKERHUB_TOKEN }}
      EUREKA_CI_SLACK_BOT_TOKEN: ${{ secrets.EUREKA_CI_SLACK_BOT_TOKEN }}

  report-results:
    needs: update-release
    runs-on: ubuntu-latest
    steps:
      - name: Check results
        env:
          UPDATED: ${{ needs.update-release.outputs.updated }}
          PR_URL: ${{ needs.update-release.outputs.pr_url }}
          UPDATES_CNT: ${{ needs.update-release.outputs.updates_cnt }}
        run: |
          echo "Updated: $UPDATED"
          echo "PR URL: $PR_URL"
          echo "Updates: $UPDATES_CNT"
```

### From Matrix Strategy

This is how the platform-lsp [`release-scan.yml`](platform-release-scan.md) calls it, with one matrix entry per configured branch.

```yaml
jobs:
  update-branches:
    needs: get-config
    permissions:
      contents: write
      pull-requests: write
    strategy:
      matrix:
        include: ${{ fromJson(needs.get-config.outputs.branch_config) }}
      fail-fast: false
      max-parallel: 3
    uses: ./.github/workflows/platform-release-update.yml
    with:
      release_branch: ${{ matrix.branch }}
      update_branch: ${{ matrix.update_branch }}
      need_pr: ${{ matrix.need_pr }}
      dry_run: ${{ inputs.dry_run }}
    secrets:
      DOCKERHUB_USERNAME: ${{ secrets.DOCKERHUB_USERNAME }}
      DOCKERHUB_TOKEN: ${{ secrets.DOCKERHUB_TOKEN }}
      EUREKA_CI_SLACK_BOT_TOKEN: ${{ secrets.EUREKA_CI_SLACK_BOT_TOKEN }}
```

## 🔄 Workflow Delegation

The workflow has four responsibilities:

1. **Interface Contract**: Accepts standardized inputs from upstream callers
2. **Concurrency Control**: Prevents simultaneous updates to the same release branch
3. **Output Propagation**: Exposes the outputs of the delegated flow workflow
4. **Notifications and Summary**: Sends Slack notifications and writes the run summary

### Workflow Structure

```yaml
jobs:
  update:
    name: Update Branch
    permissions:
      contents: write
      pull-requests: write
    uses: ./.github/workflows/platform-release-update-flow.yml
    with:
      repo: ${{ github.repository }}
      release_branch: ${{ inputs.release_branch }}
      update_branch: ${{ inputs.update_branch }}
      workflow_run_number: ${{ github.run_number }}
      dry_run: ${{ inputs.dry_run }}
      pr_reviewers: ${{ inputs.pr_reviewers }}
      pr_labels: ${{ inputs.pr_labels }}
    secrets:
      DOCKERHUB_USERNAME: ${{ secrets.DOCKERHUB_USERNAME }}
      DOCKERHUB_TOKEN: ${{ secrets.DOCKERHUB_TOKEN }}

  notify:      # runs when updated, failed or merge-queue locked
  summarize:   # always runs
```

`github.repository` is the caller repository, so `repo` is `folio-org/platform-lsp` when called from the platform-lsp scan.

### Notifications

The `notify` job runs when the platform was updated, the update failed, or the run was skipped because of a merge queue. It uses the [`release-update-notification`](../../actions/platform/release-update-notification/) action:

- **Team channel**: when `enable_team_notification` is `true` and `SLACK_NOTIF_CHANNEL` is found
- **General channel**: when `vars.GENERAL_SLACK_NOTIF_CHANNEL` is set

### Why Separate Wrapper?

- **Stable Interface**: Changes to flow logic don't affect callers
- **Concurrency Management**: Repository-level locking at wrapper level
- **Reusability**: Multiple workflows can call the same interface
- **Single Responsibility**: Delegation vs implementation are separate concerns

## 🔐 Permissions

```yaml
permissions:
  contents: read           # workflow default

jobs:
  update:
    permissions:
      contents: write      # Create/update branches and commits
      pull-requests: write # Create/update pull requests
  notify:
    permissions:
      contents: read
  summarize:
    permissions: {}
```

The calling job must grant at least `contents: write` and `pull-requests: write`.

## 🛡️ Concurrency Control

```yaml
concurrency:
  group: platform-update-${{ github.repository }}-${{ inputs.release_branch }}
  cancel-in-progress: false
```

- **Per-branch locking**: Prevents concurrent updates to same release branch
- **No cancellation**: Running workflows complete before new ones start
- **Repository-scoped**: Different repos can run concurrently

## 📊 Output Usage Patterns

### Check for Updates

```yaml
- name: Notify if updated
  if: needs.update-release.outputs.updated == 'true'
  env:
    NEW_VERSION: ${{ needs.update-release.outputs.new_version }}
    UPDATES_CNT: ${{ needs.update-release.outputs.updates_cnt }}
  run: |
    echo "Platform updated to $NEW_VERSION"
    echo "Total updates: $UPDATES_CNT"
```

### Handle Failures

```yaml
- name: Report failure
  if: needs.update-release.outputs.workflow_status == 'failure'
  env:
    FAILURE_REASON: ${{ needs.update-release.outputs.failure_reason }}
  run: |
    echo "::error::Update failed: $FAILURE_REASON"
    exit 1
```

## 🔗 Related Workflows

- **[platform-lsp release-scan.yml](platform-release-scan.md)** – Orchestrates updates across multiple release branches (calls this workflow)
- **[platform-release-update-flow.yml](platform-release-update-flow.md)** – Implements the actual update logic (called by this workflow)
- **[release-package.yml](https://github.com/folio-org/platform-lsp/blob/master/.github/docs/release-package-flow.md)** – Packages platform releases (stays in platform-lsp)

## 📝 Notes

- **Reusable only**: This workflow cannot be triggered manually or by schedule—only via `workflow_call`
- **Caller context**: `github.repository`, `github.token` and `vars.*` come from the calling repository
- **Dry run mode** prevents PR creation and changes, useful for testing the update detection logic
- **Outputs** are propagated from the delegated flow workflow, except `notification_outcome`, which comes from the `notify` job
- **Concurrency key** includes repository and release branch to prevent conflicts
- **Explicit secrets**: only the Docker Hub secrets are passed to the flow; the Slack token stays in this workflow
