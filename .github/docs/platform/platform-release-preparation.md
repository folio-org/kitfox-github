# Platform Release Preparation - Coordinated Release Management

**Orchestrated preparation of release branches across the entire FOLIO ecosystem**

**Workflow**: [`platform-release-preparation.yml`](../../workflows/platform-release-preparation.yml) in `folio-org/kitfox-github`

The Release Preparation process represents the most complex and critical component of the FOLIO Eureka CI/CD pipeline. It coordinates the creation of release branches, version alignment, and cross-repository synchronization to prepare the entire FOLIO platform for an official release.

The workflow was previously `release-preparation-orchestrator.yml` in `platform-lsp`. It now runs in `kitfox-github` and works on `folio-org/platform-lsp` remotely.

## 🎯 Purpose and Scope

Release Preparation orchestrates the transition from continuous development to structured release by:

- **Creating release branches** across 31+ application repositories and the platform
- **Coordinating version alignment** between modules, applications, and platform components
- **Managing distributed workflows** with comprehensive monitoring and reporting
- **Ensuring release readiness** through two-phase validation and execution
- **Providing comprehensive visibility** through dual notification systems

## 🏗️ Architecture Overview

```
┌─────────────────────────────────────────────────────────┐
│              RELEASE PREPARATION ARCHITECTURE           │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  🎯 ORCHESTRATOR (kitfox-github)                        │
│  ├─ Input Validation                                    │
│  ├─ Application Discovery & Merging (platform-lsp)      │
│  ├─ Two-Phase Matrix Orchestration                      │
│  ├─ Result Collection & Aggregation                     │
│  ├─ Platform State Preparation                          │
│  └─ Comprehensive Slack Notifications                   │
│                                                         │
│  🚀 DISTRIBUTED EXECUTION                               │
│  ├─ Phase 1: Validation (Check Applications)            │
│  │  ├─ Dry Run Validation Across All Apps               │
│  │  ├─ Branch Verification                              │
│  │  ├─ Version Validation                               │
│  │  └─ Prerequisites Check                              │
│  │                                                      │
│  ├─ Phase 2: Execution (Update Applications)            │
│  │  ├─ Branch Creation                                  │
│  │  ├─ Version Updates                                  │
│  │  ├─ Descriptor Modifications                         │
│  │  └─ Individual App Notifications                     │
│  │                                                      │
│  └─ Phase 3: Platform Integration                       │
│     ├─ Platform Template Updates (^VERSION constraints) │
│     ├─ Platform Branch Creation                         │
│     ├─ Config Management (update-config.yml)            │
│     └─ Platform Release Branch Push                     │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

## 📋 Process Documentation Integration

*Based on [Release Preparation Process](https://folio-org.atlassian.net/wiki/spaces/FOLIJET/pages/886178625/Release+preparation)*

The release preparation process combines the official FOLIO release methodology with the implemented distributed workflow system, ensuring both compliance with FOLIO standards and operational efficiency through automation.

## 🚀 Implementation Overview

### Capabilities

- **✅ Two-Phase Validation**: Check phase followed by execution phase
- **✅ Failure Aggregation**: Failed applications are collected and reported
- **✅ Dual Notification System**: Platform-level and individual app notifications

### Key Metrics
- **31 Application Repositories**: All updated with reusable workflows
- **Parallel Processing**: Matrix strategy with 10 concurrent executions
- **Fault Isolation**: Individual failures don't block entire release
- **Result Aggregation**: Failed application collection and comprehensive reporting

## 🔧 Technical Implementation

### Manual Trigger

**Workflow**: `platform-release-preparation.yml` in the `folio-org/kitfox-github` repository

**Trigger**: `workflow_dispatch` with manual parameter input. Only Kitfox team members and organization admins can run workflows in `kitfox-github`, so there is no separate approval job.

**Inputs**:
```yaml
inputs:
  previous_release_branch: "R2-2024"      # Source release branch (required)
  new_release_branch: "R1-2025"          # Target release branch (required)
  new_applications: "app-new1,app-new2"  # Optional new applications (flexible input)
  use_snapshot_fallback: false           # Use snapshot branch if previous not found
  use_snapshot_version: false            # Use snapshot version as base
  dry_run: true                          # Test mode (default: false)

  # Platform-specific configuration (optional)
  branch_name: "FOLIO Sunflower Release" # Display name for the release branch
  branch_description: "FOLIO LSP..."     # Description for the release branch

  # Update configuration settings (optional)
  need_pr: true                          # Require PR for version updates (default: true)
  prerelease_mode: "false"               # Module version constraints: "false", "true", or "only" (default: "false")
```

### Input Validation

The `initial-check` job validates inputs before it reads anything:

- `previous_release_branch` and `new_release_branch` must match `^R[0-9]+-[0-9]{4}(-[A-Za-z0-9]+)*$` (e.g., `R1-2025`)
- `previous_release_branch` and `new_release_branch` must differ
- `prerelease_mode` must be one of `false`, `true`, `only`
- Every entry in `new_applications` must match `^app-[a-z0-9-]+$`

### Access, Secrets and Permissions

- **Who can run it**: Only Kitfox team members and organization admins can run workflows in `kitfox-github`.
- **Platform repository**: Every checkout targets `folio-org/platform-lsp` (`persist-credentials: false`). The default branch is read from the GitHub API for `folio-org/platform-lsp`.
- **Permissions**: The workflow default is `contents: read`. The `check-applications`, `update-applications`, `commit-platform-changes` and `commit-platform-config` jobs grant `contents: write` to the reusable workflows.
- **Platform commits**: `commit-platform-changes` and `commit-platform-config` call `commit-and-push-changes.yml` with `repo: folio-org/platform-lsp` and `use_github_app: true`. The GitHub App token is scoped to `platform-lsp` with `contents: write`.
- **Secrets and variables** (configured in `kitfox-github`):
  - `EUREKA_CI_APP_KEY` (secret): passed explicitly to `release-preparation-flow.yml` and `commit-and-push-changes.yml`. Used with `vars.EUREKA_CI_APP_CLIENT_ID` to create GitHub App tokens.
  - `EUREKA_CI_SLACK_BOT_TOKEN` (secret) and `GENERAL_SLACK_NOTIF_CHANNEL` (variable): platform-level Slack notification.

### Distributed Workflow Architecture

The implementation uses a **two-layer distributed workflow architecture**. Both layers live in `kitfox-github`; the orchestrator calls the reusable workflows by local path (`./.github/workflows/...`).

#### Layer 1: Orchestrator (`platform-release-preparation.yml`)
- **Validation**: Input checks
- **Discovery**: Application list extraction from `platform-lsp` and merging
- **Orchestration**: Matrix coordination calling `release-preparation-flow.yml` directly
- **Aggregation**: Result collection from workflow artifacts
- **Notification**: Platform-level success/failure reporting

#### Layer 2: Reusable Workflows
The orchestrator directly calls centralized workflows using `uses:` syntax in matrix jobs:

**Two-Workflow Architecture**:
1. **`release-preparation-flow.yml`** - Core logic workflow
   - Template updates with `^VERSION` placeholders and `preRelease: "false"` flags
   - Version management and branch creation
   - Update-config.yml management with configurable `need_pr` and `prerelease_mode`
   - Result artifact upload for orchestrator collection
   - Called directly by the platform orchestrator in matrix jobs

2. **`release-preparation.yml`** - Public wrapper workflow
   - Calls `release-preparation-flow.yml` for core logic
   - Adds integrated notifications (team + general channels)
   - Provides workflow summary
   - Used by applications for individual release preparation

**Benefits**:
- **Pure Functionality**: No authorization logic - just execution
- **Centralized Maintenance**: Single point to change approach when needed
- **Matrix Compatibility**: Flow workflow can be called directly in matrix
- **Artifact-Based Results**: Flow uploads results for orchestrator aggregation
- **Approach Propagation**: Public wrapper ensures consistent pattern across applications

> 📚 **Detailed Documentation**: See [Release Preparation Workflow Guide](../release-preparation.md) for comprehensive technical documentation of the workflow architecture and patterns.

### Universal Actions Implementation

**Composite Actions** (folio-org/kitfox-github):

> 📋 **Action Documentation**: Each action includes comprehensive usage guides with examples. See [Universal Actions](../../CI.md#-universal-actions) for complete documentation.

#### collect-app-version
Used by `release-preparation-flow.yml`:
```yaml
- uses: folio-org/kitfox-github/.github/actions/collect-app-version@master
```

### Reusable Workflows Implementation

**Reusable Workflows** (folio-org/kitfox-github):

#### 1. release-preparation-flow.yml
- **Purpose**: Core release preparation logic
- **Features**: Template updates, version management, branch creation, result artifact upload
- **Integration**: Called directly by the platform orchestrator in matrix jobs

#### 2. release-preparation.yml
- **Purpose**: Public wrapper with integrated notifications
- **Features**: Calls flow workflow, sends Slack notifications (team + general), generates workflow summary
- **Integration**: Called by individual application repositories for team-level workflows

## 🔄 Workflow Execution Flow

### Phase 1: Validation and Discovery

```yaml
1. Input Validation
   ├─ Release branch name format
   ├─ Previous and new branch differ
   └─ prerelease_mode value

2. Application Discovery
   ├─ Verify previous branch exists and new branch does not (folio-org/platform-lsp)
   ├─ Extract applications from platform-descriptor.json on the previous release branch
   ├─ Merge with new applications (flexible input parsing, app-* names only)
   ├─ Detect the platform-lsp default branch
   └─ Generate matrix for parallel processing
```

### Phase 2: Two-Phase Distributed Orchestration

#### Phase 2a: Validation (Check Applications)
```yaml
check-applications:
  name: Check ${{ matrix.application }} Application
  needs: initial-check
  permissions:
    contents: write
  strategy:
    matrix:
      application: ${{ fromJson(needs.initial-check.outputs.applications) }}
    fail-fast: false    # Continue even if some apps fail
    max-parallel: 10
  uses: ./.github/workflows/release-preparation-flow.yml
  with:
    app_name: ${{ matrix.application }}
    repo: folio-org/${{ matrix.application }}
    previous_release_branch: ${{ inputs.previous_release_branch }}
    new_release_branch: ${{ inputs.new_release_branch }}
    use_snapshot_fallback: ${{ inputs.use_snapshot_fallback }}
    use_snapshot_version: ${{ inputs.use_snapshot_version }}
    dry_run: true  # Always dry run for validation
  secrets:
    EUREKA_CI_APP_KEY: ${{ secrets.EUREKA_CI_APP_KEY }}
```

#### Phase 2b: Execution (Update Applications)
```yaml
update-applications:
  name: Update ${{ matrix.application }} Application
  needs: [initial-check, check-applications]
  if: inputs.dry_run != true
  permissions:
    contents: write
  strategy:
    matrix:
      application: ${{ fromJson(needs.initial-check.outputs.applications) }}
    fail-fast: false
    max-parallel: 10
  uses: ./.github/workflows/release-preparation-flow.yml
  with:
    app_name: ${{ matrix.application }}
    repo: folio-org/${{ matrix.application }}
    previous_release_branch: ${{ inputs.previous_release_branch }}
    new_release_branch: ${{ inputs.new_release_branch }}
    use_snapshot_fallback: ${{ inputs.use_snapshot_fallback }}
    use_snapshot_version: ${{ inputs.use_snapshot_version }}
    dry_run: ${{ inputs.dry_run }}  # Actual dry_run value
  secrets:
    EUREKA_CI_APP_KEY: ${{ secrets.EUREKA_CI_APP_KEY }}
```

### Phase 3: Result Collection & Aggregation

```yaml
collect-results:
  needs: [initial-check, check-applications, update-applications]
  if: always() && needs.check-applications.result != 'skipped'

  steps:
    - name: Download All Application Results
      uses: actions/download-artifact@<pinned sha> # v4.3.0
      with:
        pattern: "result-*"
        path: /tmp/all-results
        merge-multiple: true

    - name: Gather Application Results
      id: gather-failures
      run: |
        all=$(jq -s '.' /tmp/all-results/*.json)

        success_count=$(jq '[.[] | select(.status=="success")] | length' <<<"$all")
        failure_count=$(jq '[.[] | select(.status!="success")] | length' <<<"$all")
        failed_apps=$(jq -r '[.[] | select(.status!="success") | .application] | join(", ")' <<<"$all")

        echo "failed_apps=$failed_apps" >> "$GITHUB_OUTPUT"
        echo "success_count=$success_count" >> "$GITHUB_OUTPUT"
        echo "failure_count=$failure_count" >> "$GITHUB_OUTPUT"
```

### Phase 4: Platform Preparation

```yaml
prepare-platform:
  needs: [initial-check, check-applications, update-applications, collect-results]

  steps:
    - name: Update Platform Template
      run: |
        # Check out folio-org/platform-lsp at the previous release branch
        # Update platform-descriptor.template.json with version constraints and preRelease flags
        # Set application versions to ^FULL.VERSION with preRelease: "false" (e.g., ^2.3.1)
        # Set eureka-components to ^VERSION placeholder with preRelease: "false"
        # Set platform version to <new_release_branch>.0
        # Upload as artifact

update-platform-config:
  needs: [initial-check, prepare-platform]
  steps:
    - name: Manage Update Config
      run: |
        # Check out folio-org/platform-lsp at its default branch (master)
        # Create/update .github/update-config.yml there
        # Add new release branch to tracked branches with configuration:
        #   - enabled: true (always enabled for new release branches)
        #   - need_pr: <from input parameter> (default: true)
        #   - preRelease: <from input parameter> (default: "false")
        #   - yarn_lock_update: "on_package_change"
        #   - name: <from input parameter> (optional, platform-specific)
        #   - description: <from input parameter> (optional, platform-specific)
        #   - ruleset.enabled: <same value as need_pr>
        # If the file is absent, seed it from .github/templates/update-config.yml.template,
        #   read from a clone of platform-lsp's default branch (master)
        # Use jq to dynamically build branch configuration
        # Use yq for reliable YAML manipulation
        # Upload as artifact with include-hidden-files: true to preserve .github/ structure

commit-platform-changes:
  uses: ./.github/workflows/commit-and-push-changes.yml
  with:
    repo: folio-org/platform-lsp
    use_github_app: true
    # Commit template to the new release branch, created from the previous release branch
    # Delete platform-descriptor.json (regenerated by CI) and .github

commit-platform-config:
  uses: ./.github/workflows/commit-and-push-changes.yml
  with:
    repo: folio-org/platform-lsp
    use_github_app: true
    # Commit config to the platform-lsp default branch
```

### Phase 5: Comprehensive Notifications

```yaml
slack_notification:
  needs: [initial-check, check-applications, update-applications, collect-results,
          prepare-platform, commit-platform-changes, update-platform-config, commit-platform-config]
  if: always() && inputs.dry_run == false

  steps:
    - name: Send SUCCESS Slack Notification
      uses: slackapi/slack-github-action@<pinned sha> # v2.1.1
      with:
        payload: |
          # Platform-level success notification with metrics

    - name: Send FAILED Slack Notification
      uses: slackapi/slack-github-action@<pinned sha> # v2.1.1
      with:
        payload: |
          # Detailed failure reporting with failed application list
```

Branch and commit links in the notification and the workflow summary point to `folio-org/platform-lsp`.

## ✋ After the branch is cut: replace the placeholders

The orchestrator leaves every `eureka-components` entry as `^VERSION_<previous>` — a placeholder, not a constraint. Component versions for a new release are not known at preparation time, so a human fills them in.

The branch is added to `update-config.yml` with `enabled: true`, so the hourly `release-scan.yml` in `platform-lsp` (which calls [`platform-release-scan.yml`](platform-release-scan.md)) picks it up on the next tick. The same commit carries `ruleset.enabled` set to the branch's `need_pr` value, and because the commit touches `update-config.yml` on `master` it also dispatches `branch-ruleset-automation.yml`, which provisions the branch's ruleset. Until the placeholders are replaced, [`platform-release-update-flow.yml`](platform-release-update-flow.md) finds them, warns, and skips the branch:

```
::warning::Descriptor template still holds unresolved placeholders, skipping update:
eureka-components[folio-kong].version='^VERSION_3.9.1'
```

The run stays green — this is a "not yet", not a failure. Nothing is committed and no PR is opened until someone edits `platform-descriptor.template.json` and replaces each `^VERSION_<x>` with a real constraint.

Two things to get right in that edit:

- **The constraint form.** `^X.Y.Z` tracks the minor, `~X.Y.Z` the patch, a plain version pins outright. `latest` is for `snapshot`, not for a release branch.
- **The platform `version`.** The orchestrator writes `<branch>.0`; leave the trailing build segment in place. `calculate-version-increment` needs it, and without it the branch reports no update on every run.

The first successful scan after that creates `platform-descriptor.json` on the branch — the orchestrator deliberately does not, since resolved versions are the update flow's output, not preparation's.

## 🔍 Advanced Features

### Flexible Input Processing

**Multi-Format Support**: Applications can be specified in multiple formats:
```bash
# Comma-separated
"app-one,app-two,app-three"

# Space-separated
"app-one app-two app-three"

# Newline-separated
"app-one
app-two
app-three"

# Mixed formats
"app-one, app-two
app-three"
```

**Implementation**: Uses `jq` parsing with `gsub("[,[:space:]]+"; "\n")` for normalization. Each resulting name must match `^app-[a-z0-9-]+$`, otherwise the run fails.

### Result Aggregation System

**Challenge**: Collecting results from 31+ parallel matrix jobs

**Solution**: Artifact-based result collection with `jq` aggregation
```yaml
# Each matrix job uploads result artifact (from release-preparation-flow.yml)
- name: Upload Result
  uses: actions/upload-artifact@v4
  with:
    name: "result-${{ inputs.app_name }}"
    path: "/tmp/results/${{ inputs.app_name }}.json"

# Aggregation job downloads and processes all results
- name: Download All Results
  uses: actions/download-artifact@<pinned sha> # v4.3.0
  with:
    pattern: "result-*"
    path: /tmp/all-results
    merge-multiple: true

- name: Aggregate Results
  run: |
    all=$(jq -s '.' /tmp/all-results/*.json)
    success_count=$(jq '[.[] | select(.status=="success")] | length' <<<"$all")
    failure_count=$(jq '[.[] | select(.status!="success")] | length' <<<"$all")
    failed_apps=$(jq -r '[.[] | select(.status!="success") | .application] | join(", ")' <<<"$all")
```

## 📊 Monitoring and Observability

### Comprehensive Logging

**GitHub Actions Annotations**:
```bash
echo "::group::Application Discovery"
echo "::notice::Found $count applications to process"
echo "::endgroup::"

echo "::error::Invalid new_release_branch 'R2'. Expected pattern: ..."
echo "::warning title=Fallback Used::Using snapshot branch as previous not found"
```

### Progress Tracking

**Matrix Job Monitoring**: Each application processed in parallel with individual progress tracking
**Status Aggregation**: Collection of success/failure counts from result artifacts

### Dual Notification System

**Platform-Level Notifications**: Comprehensive release preparation summary
**Individual App Notifications**: Per-application success/failure reporting
**Slack Integration**: Team notifications with detailed context

## 🚨 Error Handling and Recovery

### Fault Isolation

**Principle**: Individual application failures don't block entire release preparation

**Implementation**:
```yaml
strategy:
  matrix:
    application: ${{ fromJson(needs.initial-check.outputs.applications) }}
  fail-fast: false  # Critical for fault isolation
```

### Comprehensive Error Reporting

**Failed Application Collection**: Automatically identify and report failed applications
**Detailed Failure Context**: Specific error messages and workflow links
**Recovery Guidance**: Clear instructions for addressing failures

### Two-Phase Safety

**Phase 1: Validation**: Dry run across all applications to identify issues early
**Phase 2: Execution**: Real execution only after successful validation
**Safety Gate**: Execution phase only runs if validation phase succeeds

## 📈 Performance and Scalability

### Parallel Processing Optimization

**Concurrent Execution**: Up to 10 parallel matrix jobs
**Resource Efficiency**: Balanced GitHub Actions runner usage

### Scalability Features

**Dynamic Matrix**: Automatically adjusts to new applications
**Flexible Input**: Supports adding new applications on-the-fly
**Extensible Architecture**: Easy to add new processing steps or validations

## 🔧 Implementation Status

### Current Capabilities
- ✅ **Input Validation**: Branch names, `prerelease_mode` and new application names are checked up front
- ✅ **Distributed Orchestration**: 31+ repository coordination
- ✅ **Two-Phase Processing**: Validation followed by execution
- ✅ **Result Aggregation**: Comprehensive failure and success reporting
- ✅ **Platform Integration**: Complete platform state preparation
- ✅ **Dual Notifications**: Platform and application-level messaging
- ✅ **Fault Isolation**: Individual failures don't block entire process

## 🔗 Related Documentation

### Platform Documentation
- [Platform CI Overview](README.md)
- [Platform Architecture](https://github.com/folio-org/platform-lsp/blob/master/README.md)
- [Release Preparation Process](https://folio-org.atlassian.net/wiki/spaces/FOLIJET/pages/886178625/Release+preparation)
- [Eureka CI Flow Documentation](https://folio-org.atlassian.net/wiki/spaces/FOLIJET/pages/887488514/CI+flow+release)

### Technical Implementation Guides
The release preparation process relies on shared infrastructure in kitfox-github:

- **[Release Preparation Workflow](../release-preparation.md)** - Individual application release preparation workflow
- **[Release Preparation Flow](../release-preparation-flow.md)** - Core release preparation logic workflow
- **[Application Update](../application-update.md)** - Application update orchestrator workflow
- **[Commit and Push Changes](../commit-and-push-changes.md)** - Reusable commit workflow
- **[Post-Release Bump](platform-post-release-bump.md)** - Snapshot version bump after the release branch is cut

### Implementation References
- [Platform Release Preparation](../../workflows/platform-release-preparation.yml) - Platform-level orchestration workflow
- [Reusable Workflow: release-preparation-flow.yml](../../workflows/release-preparation-flow.yml) - Core logic workflow
- [Reusable Workflow: release-preparation.yml](../../workflows/release-preparation.yml) - Public wrapper with notifications
- [update-config.yml.template](https://github.com/folio-org/platform-lsp/blob/master/.github/templates/update-config.yml.template) - Seed for the platform `update-config.yml`

---

**Status**: Production Ready
**Maintained by**: Kitfox Team DevOps
**Last Updated**: December 2026
**Implementation**: Fully Deployed Across FOLIO Ecosystem
