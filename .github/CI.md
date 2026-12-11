# Workflow Implementation Guide

**kitfox-github Workflow Infrastructure** - Implementation details, usage patterns, and technical documentation for reusable GitHub Actions workflows.

## 🎯 Overview

This directory contains the **workflow infrastructure** that powers FOLIO's distributed CI/CD operations. These workflows are designed to be called from other repositories across the FOLIO ecosystem, providing standardized, secure, and efficient automation.

## 🏗️ Workflow Architecture

### Reusable Workflow Pattern

Most workflows in this repository follow the `workflow_call` pattern, enabling:

- **🔄 Cross-Repository Reuse**: Called from multiple FOLIO repositories
- **🛡️ Security Separation**: Authorization handled by calling repositories
- **📊 Result Aggregation**: Structured outputs for orchestrator consumption
- **🧪 Testing Support**: Built-in dry-run capabilities for safe validation

The platform workflows (`platform-*.yml`) are the exception: most of them run in this repository by `workflow_dispatch`. See [Platform Workflows (platform-lsp)](#platform-workflows-platform-lsp).

### Workflow Hierarchy

The workflows follow a layered architecture:

```
┌─────────────────────────────────────────────────────────────┐
│                   High-Level Orchestrators                  │
│  • application-update.yml (unified)                         │
│  • release-preparation.yml                                  │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                        Flow Layer                           │
│  • application-update-flow.yml                              │
│  • release-application-version-flow.yml                     │
│  • platform-release-pr-check.yml                            │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                      Core Utilities                         │
│  • commit-and-push-changes.yml                              │
└─────────────────────────────────────────────────────────────┘
```

### Distributed Coordination Model

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│  Platform repo  │    │  kitfox-github   │    │  Worker Repos   │
│  (platform-lsp) │───▶│                  │◀───│  (app-*)        │
│                 │    │ • Platform       │    │                 │
│ • Descriptor    │    │   orchestrators  │    │ • Execution     │
│ • Thin caller   │    │ • Reusable       │    │ • Reporting     │
│   (release-scan)│    │   workflows      │    │ • Notifications │
│                 │    │ • Actions        │    │                 │
└─────────────────┘    └──────────────────┘    └─────────────────┘
```

## 📋 Available Workflows

### High-Level Orchestrators

#### Application Update
**File**: [`application-update.yml`](workflows/application-update.yml)
**Purpose**: Unified configuration-driven orchestrator for updating FOLIO application module dependencies across all branch types
**Documentation**: [Application Update Guide](docs/application-update.md)

**Key Features**:
- Configuration-driven behavior from `update-config.yml`
- Supports all branch types (snapshot, release, custom)
- Handles both direct commits and PR-based updates
- Flexible pre-release mode (true/false/only)
- Built-in Slack notifications (team and general channels)
- Comprehensive workflow summary generation
- Platform descriptor integration
- FAR registry support
- Dry-run mode for testing

#### Release Preparation
**File**: [`release-preparation.yml`](workflows/release-preparation.yml)
**Purpose**: Release branch creation and preparation with template-based version management
**Documentation**: [Release Preparation Guide](docs/release-preparation.md)

**Key Features**:
- Creates new release branches from previous releases or snapshots
- **Template-based approach**: Updates `application.template.json` with `^VERSION` placeholders
- **State file management**: Deletes generated state files (application.lock.json) for CI regeneration
- **Update configuration**: Manages `update-config.yml` to track branches for automatic updates
- **GitHub API integration**: Dynamic default branch detection using GitHub API
- Handles both snapshot and release version sources
- Updates Maven pom.xml version if present
- Separate commits for release branch and configuration updates
- Comprehensive Git operations with error handling
- Dry-run support for safe testing

### Flow Layer

#### Application Update Flow
**File**: [`application-update-flow.yml`](workflows/application-update-flow.yml)
**Purpose**: Core application update flow implementation for all branch types
**Documentation**: [Application Update Flow Guide](docs/application-update-flow.md)

#### Release Application Version Flow
**File**: [`release-application-version-flow.yml`](workflows/release-application-version-flow.yml)
**Purpose**: Creates GitHub Releases with git tags and application-descriptor.json assets
**Documentation**: [Release Application Version Flow Guide](docs/release-application-version-flow.md)

**Key Features**:
- Creates `v{version}` tag on specified commit
- Uploads `application-descriptor.json` as release asset
- Idempotent re-runs (skips if release exists)
- SNAPSHOT version guard
- Built-in Slack notifications and workflow summary
- Dry-run mode for testing
- Called automatically from post-update-flow or manually via per-app-repo wrapper

#### Post-Update Flow
**File**: [`post-update-flow.yml`](workflows/post-update-flow.yml)
**Purpose**: Runs after an update lands on an application branch (merged update PR or direct commit): publishes the descriptor to FAR, deletes the update branch and creates a release, as `update-config.yml` allows; dispatched by the webhook listener
**Documentation**: [Post-Update Flow Guide](docs/post-update-flow.md)

**Key Features**:
- Coordinates update, verification, and commit operations
- Module version discovery from FOLIO registry
- Supports both direct commits and PR-based updates
- Application descriptor generation and validation
- FAR registry integration
- Platform descriptor fetching and validation
- Rollback handling on failures
- Comprehensive output for upstream workflows

#### Application Update Router
**File**: [`application-update-router.yml`](workflows/application-update-router.yml)
**Purpose**: Starts the update of the applications that contain a module when the module publishes a new version; dispatched by the webhook listener
**Documentation**: [Application Update Router Guide](docs/application-update-router.md)

### Core Utility Workflows

#### Branch Ruleset Automation
**File**: [`branch-ruleset-automation.yml`](workflows/branch-ruleset-automation.yml) → [`branch-ruleset-automation-flow.yml`](workflows/branch-ruleset-automation-flow.yml)
**Purpose**: Provision GitHub branch rulesets declaratively from a repository's `update-config.yml`
**Documentation**: [Branch Ruleset Automation](docs/branch-ruleset-automation.md), [Update Configuration Schema](docs/update-config.md)
**Trigger**: `workflow_dispatch`, dispatched by the GitHub App webhook on a `push` to `master` touching `.github/update-config.yml`

**Key Features**:
- Serves every `folio-org/app-*` repository and `folio-org/platform-lsp`
- Matrix execution: one flow job per configured branch
- Emits `required_status_checks` and `merge_queue` rules; no ruleset is ever created by hand
- `ruleset.enabled` controls enforcement — `false` disables an existing ruleset, and skips when none exists

#### Commit and Push Changes
**File**: [`commit-and-push-changes.yml`](workflows/commit-and-push-changes.yml)
**Purpose**: Generic Git operations for committing and pushing changes
**Documentation**: [Commit and Push Changes Guide](docs/commit-and-push-changes.md)

**Key Features**:
- Atomic Git operations with error handling
- Standardized commit message formatting
- Branch management and pushing
- **File deletion**: Supports deleting specified files before commit (multiline list format)
- Source branch specification for new branch creation
- GitHub App or standard token authentication
- Dry-run support for validation
- Rollback capabilities

#### Validate Application
**Action**: [`validate-application`](actions/validate-application/)
**Purpose**: Application descriptor validation
**Documentation**: [Validate Application Action README](actions/validate-application/README.md)

**Key Features**:
- Application descriptor validation
- Module interface integrity checks
- Conditional dependency validation
- Comprehensive error reporting
- Integration with FAR registry for validation

#### Publish Application Descriptor
**Action**: [`publish-app-descriptor`](actions/publish-app-descriptor/)
**Purpose**: Publish application descriptors to FAR
**Documentation**: [Publish Application Descriptor README](actions/publish-app-descriptor/README.md)

**Key Features**:
- Publishes validated descriptors to FAR
- Sends the FAR write header from `far-write-token` without putting it on the command line
- Supports artifact and file path inputs
- Unique temporary directories to avoid conflicts
- Comprehensive error handling

#### Unpublish Application Descriptor
**Action**: [`unpublish-app-descriptor`](actions/unpublish-app-descriptor/)
**Purpose**: Remove application descriptors from FAR
**Documentation**: [Unpublish Application Descriptor README](actions/unpublish-app-descriptor/README.md)

**Key Features**:
- Removes descriptors from FAR registry
- Used in cleanup-on-failure scenarios
- Comprehensive error handling

## Platform Workflows (platform-lsp)

The CI for [`folio-org/platform-lsp`](https://github.com/folio-org/platform-lsp) lives in this repository. Workflows are `workflows/platform-*.yml`; their composite actions are under [`actions/platform/`](actions/platform/).
**Documentation**: [Platform CI Documentation Index](docs/platform/README.md)

| Workflow | Trigger | Runs in | Documentation |
|----------|---------|---------|---------------|
| [`platform-release-update.yml`](workflows/platform-release-update.yml) | `workflow_call` from the platform-lsp `release-scan.yml` branch matrix, one call per configured branch | platform-lsp | [Release Scan](docs/platform/platform-release-scan.md), [Release Update](docs/platform/platform-release-update.md) |
| [`platform-release-update-flow.yml`](workflows/platform-release-update-flow.yml) | `workflow_call` from `platform-release-update.yml` | platform-lsp | [Release Update Flow](docs/platform/platform-release-update-flow.md) |
| [`platform-update-router.yml`](workflows/platform-update-router.yml) | `workflow_dispatch` by the webhook listener when a component build or `post-update-flow.yml` succeeds | kitfox-github | [Update Router](docs/platform/platform-update-router.md) |
| [`platform-release-pr-check.yml`](workflows/platform-release-pr-check.yml) | `workflow_dispatch` by the webhook listener on platform-lsp `pull_request`, `check_suite` and `check_run` events | kitfox-github | [Release PR Check](docs/platform/platform-release-pr-check.md) |
| [`platform-merge-queue-check.yml`](workflows/platform-merge-queue-check.yml) | `workflow_dispatch` by the webhook listener on platform-lsp `merge_group` events | kitfox-github | [Merge Queue Check](docs/platform/platform-merge-queue-check.md) |
| [`platform-post-merge-flow.yml`](workflows/platform-post-merge-flow.yml) | `workflow_dispatch` by the webhook listener on platform-lsp `pull_request` `closed` | kitfox-github | [Post-Merge Flow](docs/platform/platform-post-merge-flow.md) |
| [`platform-application-update.yml`](workflows/platform-application-update.yml) | Manual `workflow_dispatch` | kitfox-github | [Application Update](docs/platform/platform-application-update.md) |
| [`platform-release-preparation.yml`](workflows/platform-release-preparation.yml) | Manual `workflow_dispatch` | kitfox-github | [Release Preparation](docs/platform/platform-release-preparation.md) |
| [`platform-post-release-bump.yml`](workflows/platform-post-release-bump.yml) | Manual `workflow_dispatch` | kitfox-github | [Post-Release Bump](docs/platform/platform-post-release-bump.md) |
| [`platform-toggle-app-workflow.yml`](workflows/platform-toggle-app-workflow.yml) | Manual `workflow_dispatch` | kitfox-github | [Toggle App Workflow](docs/platform/platform-toggle-app-workflow.md) |

**Access model**:
- The release scan chain runs in platform-lsp context with its `github.token`. Commits are authored by `eureka-ci[bot]`, pull requests are opened by `github-actions[bot]`. platform-lsp holds no GitHub App key.
- The webhook-dispatched workflows check out `folio-org/platform-lsp` explicitly. Each job mints its own Eureka CI App token, scoped to the `platform-lsp` repository and to the permissions that job needs (for example `checks: write` for check runs, `contents: write` for branch cleanup).
- The Stripes build in `platform-release-pr-check.yml` and `platform-merge-queue-check.yml` runs in a job with `permissions: {}` and no secrets.
- The check run name stays `eureka-ci/release-platform-validation`, published as the Eureka CI App.
- The manual workflows have no approval job. Only the Kitfox team and organization admins can run workflows in this repository.

**What stays in platform-lsp**: the thin `release-scan.yml` caller, `release-package.yml` with the `folio-release-creator` and `slack-notification` actions, `.github/update-config.yml`, and `.github/templates/update-config.yml.template` (read from platform-lsp `master` by `platform-release-preparation.yml`). See [platform-lsp CI](https://github.com/folio-org/platform-lsp/blob/master/.github/CI.md).

### Secrets and Variables for Platform Workflows

**kitfox-github repository secrets**:

| Secret | Used by |
|--------|---------|
| `EUREKA_CI_APP_KEY` | Eureka CI App private key. Webhook-dispatched workflows and `platform-toggle-app-workflow.yml` mint tokens with it; `platform-application-update.yml`, `platform-release-preparation.yml` and `platform-post-release-bump.yml` pass it to the reusable flows they call |
| `EUREKA_CI_SLACK_BOT_TOKEN` | Slack notifications from the kitfox-github platform workflows |
| `JENKINS_USER`, `JENKINS_API_TOKEN` | Deployment step of `platform-merge-queue-check.yml` |
| `EUREKA_HEADER_KEY`, `EUREKA_HEADER_VALUE` | `platform-application-update.yml`, passed to `application-update-flow.yml` |
| `EUREKA_REGISTRY_S3_ACCESS_KEY_ID`, `EUREKA_REGISTRY_S3_SECRET_ACCESS_KEY` | `platform-application-update.yml`, passed to `application-update-flow.yml` |

**kitfox-github repository variables**:

| Variable | Used by |
|----------|---------|
| `EUREKA_CI_APP_CLIENT_ID` | Client ID of the Eureka CI App, paired with `EUREKA_CI_APP_KEY` |
| `FAR_URL` | `platform-release-pr-check.yml`, `platform-merge-queue-check.yml`, and `application-update-flow.yml` when called by `platform-application-update.yml` |
| `JENKINS_URL` | Deployment step of `platform-merge-queue-check.yml` |
| `GENERAL_SLACK_NOTIF_CHANNEL` | General Slack channel for the kitfox-github platform workflows |

**platform-lsp secrets and variables** (used by the release scan chain, which runs in platform-lsp context):

| Name | Kind | Used by |
|------|------|---------|
| `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN` | Secret | Eureka component version lookups; passed explicitly by `release-scan.yml` |
| `EUREKA_CI_SLACK_BOT_TOKEN` | Secret | Release update notifications; passed explicitly by `release-scan.yml` |
| `FAR_URL` | Variable | Required by `platform-release-update-flow.yml`; must be an `https` URL, otherwise input validation fails |
| `GENERAL_SLACK_NOTIF_CHANNEL` | Variable | `platform-release-update.yml` notifications |
| `SLACK_NOTIF_CHANNEL` | Variable | Team channel; looked up through the API by the platform workflows |

The `vars` and `secrets` contexts of a reusable workflow resolve in the caller. The release scan chain therefore reads platform-lsp values, not kitfox-github ones.

## 🔧 Universal Actions

### Core Infrastructure Actions

Each action includes comprehensive documentation with usage examples, input/output specifications, and implementation details.

#### Workflow Orchestration

##### Orchestrate External Workflow
**Documentation**: [`actions/orchestrate-external-workflow/README.md`](actions/orchestrate-external-workflow/README.md)
**Purpose**: Universal workflow triggering and monitoring across repositories
**Key Features**: UUID dispatch tracking, YAML parameters, polling with timeout, exit status monitoring

#### Pull Request Management

##### Create PR
**Documentation**: [`actions/create-pr/README.md`](actions/create-pr/README.md)
**Purpose**: Automated pull request creation with duplicate detection
**Key Features**: Label management, reviewer assignment, existing PR detection, graceful error handling

##### Update PR
**Documentation**: [`actions/update-pr/README.md`](actions/update-pr/README.md)
**Purpose**: Update existing pull requests with new content and metadata
**Key Features**: Selective updates, label and reviewer management, content preservation

##### Get PR Info
**Documentation**: [`actions/get-pr-info/README.md`](actions/get-pr-info/README.md)
**Purpose**: Fetch detailed pull request information
**Key Features**: Cross-repository support, label retrieval, branch information, state checking

##### Is Commit in PR
**Documentation**: [`actions/is-commit-in-pr/README.md`](actions/is-commit-in-pr/README.md)
**Purpose**: Verify commit SHA exists in pull request
**Key Features**: Security validation, pagination support, short/full SHA matching

#### Application Management

##### Generate Application Descriptor
**Documentation**: [`actions/generate-application-descriptor/README.md`](actions/generate-application-descriptor/README.md)
**Purpose**: Generate or update FOLIO application descriptors using template-driven version resolution
**Key Features**: Template-driven updates, semver constraint resolution, module synchronization, artifact validation, Maven integration

##### Collect Application Version
**Documentation**: [`actions/collect-app-version/README.md`](actions/collect-app-version/README.md)
**Purpose**: Maven version extraction and semantic version parsing
**Key Features**: POM.xml parsing, semantic version handling, version state detection

#### Configuration and Security

##### Get Release Config
**Documentation**: [`actions/get-update-config/README.md`](actions/get-update-config/README.md)
**Purpose**: Read and validate release configuration from repository files
**Key Features**: Branch validation, configuration parsing, dynamic workflow configuration

##### Validate Team Membership
**Documentation**: [`actions/validate-team-membership/README.md`](actions/validate-team-membership/README.md)
**Purpose**: Team-based authorization for critical operations
**Key Features**: Real-time team validation, multi-org support, boolean authorization output

## 🚀 Usage Patterns

### Calling a Reusable Workflow

```yaml
jobs:
  update-application:
    uses: folio-org/kitfox-github/.github/workflows/application-update.yml@master
    with:
      app_name: ${{ github.event.repository.name }}
      repo: ${{ github.repository }}
      branch: <branch>
      workflow_run_number: ${{ github.run_number }}
    secrets:
      EUREKA_HEADER_KEY: ${{ secrets.EUREKA_HEADER_KEY }}
      EUREKA_HEADER_VALUE: ${{ secrets.EUREKA_HEADER_VALUE }}
      EUREKA_REGISTRY_S3_ACCESS_KEY_ID: ${{ secrets.EUREKA_REGISTRY_S3_ACCESS_KEY_ID }}
      EUREKA_REGISTRY_S3_SECRET_ACCESS_KEY: ${{ secrets.EUREKA_REGISTRY_S3_SECRET_ACCESS_KEY }}
      EUREKA_CI_SLACK_BOT_TOKEN: ${{ secrets.EUREKA_CI_SLACK_BOT_TOKEN }}
```

### Workflow Outputs

All orchestrator workflows provide structured outputs:

```yaml
outputs:
  update_result:
    description: 'Result of the update operation'
  updated:
    description: 'Whether changes were made'
  new_version:
    description: 'New application version'
  notification_outcome:
    description: 'Status of notifications'
```

### Error Handling

Workflows implement comprehensive error handling:

- **Graceful Failures**: Non-blocking notification failures
- **Rollback Support**: Automatic rollback on critical failures
- **Dry-Run Mode**: Safe testing without making changes
- **Status Tracking**: Complete status reporting through outputs

## 📚 Implementation Details

### Security Considerations

- **GitHub App Authentication**: Used for cross-repository operations
- **Secrets Management**: Inherited from calling workflows
- **Team-Based Authorization**: Critical operations require team membership
- **Token Scope Validation**: Minimal required permissions

### Performance Optimization

- **Parallel Execution**: Matrix strategies for bulk operations
- **Artifact Caching**: Reuse of platform descriptors
- **Conditional Steps**: Skip unnecessary operations
- **Concurrency Control**: Prevent duplicate runs

### Monitoring and Observability

- **Workflow Summaries**: Comprehensive GitHub Action summaries
- **Slack Notifications**: Real-time status updates
- **Structured Outputs**: Machine-readable results
- **Detailed Logging**: Step-by-step execution logs

## 📖 Documentation

### Workflow Documentation

#### High-Level Orchestrators
- **[Application Update](docs/application-update.md)**: Unified configuration-driven application update orchestrator
- **[Release Preparation](docs/release-preparation.md)**: Release branch creation and setup

#### Flow Layer
- **[Application Update Flow](docs/application-update-flow.md)**: Core application update flow implementation
- **[Release Application Version Flow](docs/release-application-version-flow.md)**: GitHub Release creation with tagging and asset upload
- **[Post-Update Flow](docs/post-update-flow.md)**: FAR publishing, update branch cleanup and release after an update lands
- **[Application Update Router](docs/application-update-router.md)**: Starts application updates when a module publishes a new version

#### Core Utilities
- **[Commit and Push Changes](docs/commit-and-push-changes.md)**: Git operations management
- **[Branch Ruleset Automation](docs/branch-ruleset-automation.md)**: Declarative branch ruleset provisioning
- **[Update Configuration Schema](docs/update-config.md)**: `update-config.yml` reference, including rulesets
- **[Merge Queue Check](docs/merge-queue-check.md)**: Validation of merge groups
- **[Validate Application Action](actions/validate-application/README.md)**: Application descriptor validation
- **[Publish Application Descriptor](actions/publish-app-descriptor/README.md)**: Publish descriptors to FAR
- **[Unpublish Application Descriptor](actions/unpublish-app-descriptor/README.md)**: Remove descriptors from FAR

#### Platform (platform-lsp)
- **[Platform CI Documentation Index](docs/platform/README.md)**: Overview of the platform workflows
- **[Snapshot Flow](docs/platform/snapshot-flow.md)** and **[Release Flow](docs/platform/release-flow.md)**: Architecture guides
- **[Release Scan](docs/platform/platform-release-scan.md)**, **[Release Update](docs/platform/platform-release-update.md)**, **[Release Update Flow](docs/platform/platform-release-update-flow.md)**: Platform branch updates
- **[Update Router](docs/platform/platform-update-router.md)**: Starts a platform update when a component or an application has a new version
- **[Release PR Check](docs/platform/platform-release-pr-check.md)**, **[Merge Queue Check](docs/platform/platform-merge-queue-check.md)**, **[Post-Merge Flow](docs/platform/platform-post-merge-flow.md)**: Webhook-dispatched validation and cleanup
- **[Application Update](docs/platform/platform-application-update.md)**, **[Release Preparation](docs/platform/platform-release-preparation.md)**, **[Post-Release Bump](docs/platform/platform-post-release-bump.md)**, **[Toggle App Workflow](docs/platform/platform-toggle-app-workflow.md)**: Manual orchestrators


### Implementation References

- **[FOLIO Release Process](https://folio-org.atlassian.net/wiki/spaces/FOLIJET/pages/886178625/Release+preparation)**: Official release preparation documentation
- **[Eureka CI Flow](https://folio-org.atlassian.net/wiki/spaces/FOLIJET/pages/887488514/CI+flow+release)**: FOLIO CI/CD process overview
- **[Slack Integration](https://api.slack.com/messaging/composing)**: Slack message formatting and best practices

---

**Infrastructure Team**: Kitfox DevOps
**Last Updated**: December 2026
**Purpose**: Workflow Implementation and Usage Guide
