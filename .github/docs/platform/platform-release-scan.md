# Platform Release Scan Workflow

**Automated discovery and update orchestration for platform release branches**

The Platform Release Scan workflow orchestrates the automated discovery and update of platform release branches. It identifies configured release branches, maps them to their update branches, and triggers update workflows for each branch in parallel.

- **Workflow**: [`release-scan.yml`](https://github.com/folio-org/platform-lsp/blob/master/.github/workflows/release-scan.yml) in platform-lsp (schedule and `workflow_dispatch`)
- **Called per branch**: [`platform-release-update.yml`](../../workflows/platform-release-update.yml) in kitfox-github (`workflow_call`)

The configuration lookup and the branch matrix stay in the platform-lsp workflow itself. The GitHub UI groups jobs
only by the top-level jobs of the triggered run, so each branch shows up as its own `Update <branch>` group.

The whole chain runs in the platform-lsp context. It uses the platform-lsp `github.token`. Commits are authored by `eureka-ci[bot]`, pull requests are opened by `github-actions[bot]`. platform-lsp holds no GitHub App key.

## 🎯 Purpose

Automates the platform release update process by:

- **Discovering release branches** from repository configuration
- **Orchestrating updates** across multiple release branches concurrently
- **Creating pull requests** with updated module versions
- **Supporting dry runs** for safe validation before production execution

## 🏗️ Workflow Architecture

```mermaid
flowchart TD
    A[Trigger: Schedule/Manual] --> B[Get Configuration]
    B --> C{Branches Found?}
    C -->|No| D[Exit]
    C -->|Yes| E[Build Matrix]
    E --> F[Update Branches Matrix]
    F --> G1[Release Update: Branch 1]
    F --> G2[Release Update: Branch 2]
    F --> G3[Release Update: Branch N]
    G1 --> H[PR Created/Updated]
    G2 --> H
    G3 --> H
    
    style B fill:#e1f5ff
    style E fill:#e1f5ff
    style F fill:#fff4e1
    style H fill:#e8f5e9
```

## ⚙️ Configuration

### Repository Configuration

The workflow reads configuration from the caller repository's `.github/update-config.yml`
([platform-lsp](https://github.com/folio-org/platform-lsp/blob/master/.github/update-config.yml)) on `master`,
through the shared [`get-update-config`](../../actions/get-update-config/README.md) action:

```yaml
update_config:
  enabled: true                                 # master switch for the whole repository
  update_branch_format: version-update/{0}      # {0} = branch name
  labels:
    - version-update
  pr_reviewers:
    - folio-org/kitfox
    - folio-org/fse-platform
  ruleset:                                      # branch rulesets, applied by kitfox-github
    enabled: true
    required_checks:
      - context: "eureka-ci/release-platform-validation"

branches:
  - snapshot:
      enabled: true
      need_pr: false                            # direct commit
      pre_release: "only"
      ruleset:
        enabled: false                          # no ruleset while the branch takes direct commits
  - R1-2026:
      enabled: true
      need_pr: true                             # update PR
      pre_release: "false"
      ruleset:
        enabled: true
```

`branches` is a list of single-key maps; a branch whose `enabled` is not `true` is skipped entirely, before
its ruleset is even resolved, so an existing ruleset is left untouched rather than disabled.

The `ruleset` block is not consumed by this workflow. It is read by `branch-ruleset-automation.yml` in
kitfox-github, dispatched on a push that touches this file. See
[Update Configuration Schema](../update-config.md)
for the full schema, including the deep-merge rules between the global and per-branch blocks.

### Workflow Inputs

| Input | Type | Default | Description |
|-------|------|---------|-------------|
| `dry_run` | boolean | `false` | `workflow_dispatch` input: run without creating PRs. Scheduled runs pass `false` |

### Secrets

The workflow passes explicit secrets from platform-lsp to `platform-release-update.yml`; there is no `secrets: inherit`.

| Secret | Required | Description |
|--------|----------|-------------|
| `DOCKERHUB_USERNAME` | No | Docker Hub username for Eureka component version lookups |
| `DOCKERHUB_TOKEN` | No | Docker Hub token for Eureka component version lookups |
| `EUREKA_CI_SLACK_BOT_TOKEN` | No | Slack bot token for update notifications |

### Variables

Variables are read from the caller context (platform-lsp repository or organization variables):

| Variable | Used by | Description |
|----------|---------|-------------|
| `FAR_URL` | [platform-release-update-flow](platform-release-update-flow.md) | FAR base URL; must be an `https://` URL |
| `GENERAL_SLACK_NOTIF_CHANNEL` | [platform-release-update](platform-release-update.md) | General Slack channel for notifications (optional) |

## 🚀 Usage

### Workflow

platform-lsp `.github/workflows/release-scan.yml`, shortened:

```yaml
on:
  schedule:
    - cron: '0 * * * *'
  workflow_dispatch:
    inputs:
      dry_run:
        type: boolean
        default: false

permissions: {}

jobs:
  get-config:
    permissions:
      contents: read
    # get-update-config action

  update-branches:
    name: Update ${{ matrix.branch }}
    needs: get-config
    permissions:
      contents: write
      pull-requests: write
    strategy:
      matrix:
        include: ${{ fromJson(needs.get-config.outputs.branch_config) }}
      fail-fast: false
      max-parallel: 3
    uses: folio-org/kitfox-github/.github/workflows/platform-release-update.yml@master
    with:
      release_branch: ${{ matrix.branch }}
      # the other branch settings from the matrix entry
      dry_run: ${{ github.event_name == 'workflow_dispatch' && inputs.dry_run || false }}
    secrets:
      DOCKERHUB_USERNAME: ${{ secrets.DOCKERHUB_USERNAME }}
      DOCKERHUB_TOKEN: ${{ secrets.DOCKERHUB_TOKEN }}
      EUREKA_CI_SLACK_BOT_TOKEN: ${{ secrets.EUREKA_CI_SLACK_BOT_TOKEN }}
```

### Manual Execution

Trigger in platform-lsp via GitHub Actions UI:
```
Actions → Release Update Scheduler → Run workflow
  ├─ Branch: master
  └─ Dry run: ☑ (optional)
```

### Scheduled Execution

The workflow runs hourly (`cron: '0 * * * *'`).

## 🔄 Job Flow

### 1. Get Configuration
- Retrieves release branch configuration from platform-lsp `master` with `github.token`
- Extracts PR reviewer and label settings
- Builds branch-to-update-branch mapping

### 2. Update Branches (Matrix)
- Executes [`platform-release-update.yml`](../../workflows/platform-release-update.yml) for each branch
- Runs up to 3 branches concurrently (`max-parallel: 3`)
- Continues on failure (`fail-fast: false`)
- Passes configuration and the three secrets to child workflows

## 🔐 Permissions

- Workflow level: `permissions: {}`
- `get-config` job: `contents: read`
- `update-branches` job: `contents: write` (commits and branches) and `pull-requests: write` (create and update PRs)

## 🛡️ Concurrency Control

Prevents overlapping executions:
- Scheduled runs use single `scheduled` group
- Manual runs grouped by branch reference
- No cancellation of in-progress runs

## 📋 Related Workflows

- [platform-release-update.md](platform-release-update.md) – Individual branch update workflow
- [platform-release-update-flow.md](platform-release-update-flow.md) – Core update flow
- [update-config.yml](https://github.com/folio-org/platform-lsp/blob/master/.github/update-config.yml) – platform-lsp configuration
- [Update Configuration Schema](../update-config.md) – the schema it follows

## 🔍 Monitoring

Runs appear in platform-lsp:
```bash
gh run list --repo folio-org/platform-lsp --workflow=release-scan.yml
gh run view <run-id> --repo folio-org/platform-lsp --log
```

View matrix job results:
```bash
gh run view <run-id> --repo folio-org/platform-lsp --json jobs --jq '.jobs[] | select(.name | contains("Update")) | {name, conclusion}'
```

