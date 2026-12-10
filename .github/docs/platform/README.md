# Platform CI Documentation Index

This directory documents the CI/CD workflows for the FOLIO platform repository [`folio-org/platform-lsp`](https://github.com/folio-org/platform-lsp).

The workflows live in `folio-org/kitfox-github` under `.github/workflows/platform-*.yml`. Their composite actions live under [`.github/actions/platform/`](../../actions/platform/). They run in one of three ways:

| Trigger | Workflows | Runs in | Credentials |
|---------|-----------|---------|-------------|
| Schedule (hourly) and manual dispatch in platform-lsp | platform-lsp `release-scan.yml` (branch matrix) → `platform-release-update.yml` → `platform-release-update-flow.yml` (`workflow_call`) | platform-lsp | `github.token` of platform-lsp; commits authored by `eureka-ci[bot]`, pull requests opened by `github-actions[bot]` |
| Webhook listener dispatch | `platform-release-pr-check.yml`, `platform-merge-queue-check.yml`, `platform-post-merge-flow.yml` | kitfox-github | Eureka CI GitHub App token scoped to platform-lsp |
| Manual `workflow_dispatch` | `platform-application-update.yml`, `platform-release-preparation.yml`, `platform-post-release-bump.yml`, `platform-toggle-app-workflow.yml` | kitfox-github | Eureka CI GitHub App key passed to the reusable flows |

Only the Kitfox team and organization admins can run workflows in kitfox-github, so the manual workflows have no separate approval step.

The release package workflow (`release-package.yml`) stays in platform-lsp. Its documentation is [Release Package Flow](https://github.com/folio-org/platform-lsp/blob/master/.github/docs/release-package-flow.md) in that repository.

## 📋 Table of Contents

### Release Management

| Document | Description | Type |
|----------|-------------|------|
| [Release Flow](./release-flow.md) | Production of final release artifacts from prepared release branches | Architecture Guide |
| [Release Preparation](./platform-release-preparation.md) | Orchestrated preparation of release branches across the FOLIO application repositories | Workflow Documentation |
| [Post-Release Bump](./platform-post-release-bump.md) | Version bump of application repositories after a release | Workflow Documentation |
| [Release Package Flow](https://github.com/folio-org/platform-lsp/blob/master/.github/docs/release-package-flow.md) | Packaging and upload of platform release artifacts (stays in platform-lsp) | Workflow Documentation |
| [Release PR Check](./platform-release-pr-check.md) | Validation of platform release pull requests including descriptors and dependencies | Workflow Documentation |
| [Merge Queue Check](./platform-merge-queue-check.md) | Validation of merge groups of platform release branches under the same required check | Workflow Documentation |

### Release Update Workflows

| Document | Description | Type |
|----------|-------------|------|
| [Release Scan](./platform-release-scan.md) | Discovery and update orchestration for platform release branches | Workflow Documentation |
| [Release Update](./platform-release-update.md) | Reusable workflow for updating individual platform release branches | Workflow Documentation |
| [Release Update Flow](./platform-release-update-flow.md) | Core execution workflow for platform release updates | Architecture Guide |
| [Post-Merge Flow](./platform-post-merge-flow.md) | Cleanup of the update branch after a platform update pull request is merged | Workflow Documentation |

### Application Repository Orchestration

| Document | Description | Type |
|----------|-------------|------|
| [Application Update](./platform-application-update.md) | Configuration-driven update of application repositories listed in the platform descriptor | Workflow Documentation |
| [Toggle App Workflow](./platform-toggle-app-workflow.md) | Enable or disable a workflow across application repositories | Workflow Documentation |

### Continuous Integration

| Document | Description | Type |
|----------|-------------|------|
| [Snapshot Flow](./snapshot-flow.md) | Continuous integration for ongoing FOLIO development | Architecture Guide |

---

## 🎯 Documentation by Purpose

### For Understanding the Release Process

1. **[Release Preparation](./platform-release-preparation.md)** - Start here to understand how FOLIO releases are prepared across the application repositories
2. **[Release Flow](./release-flow.md)** - Learn how prepared release branches become production-ready artifacts
3. **[Release Package Flow](https://github.com/folio-org/platform-lsp/blob/master/.github/docs/release-package-flow.md)** - Understand the packaging and upload process for release artifacts
4. **[Post-Release Bump](./platform-post-release-bump.md)** - See how application versions are bumped after a release

### For Working with Release Updates

1. **[Release Scan](./platform-release-scan.md)** - Understand how release branches are discovered and update workflows are orchestrated
2. **[Release Update](./platform-release-update.md)** - Learn about the reusable interface for triggering release updates
3. **[Release Update Flow](./platform-release-update-flow.md)** - Deep dive into the execution engine for platform updates
4. **[Post-Merge Flow](./platform-post-merge-flow.md)** - See what happens to the update branch after its pull request is merged

### For Continuous Integration

1. **[Snapshot Flow](./snapshot-flow.md)** - Understand daily development integration and snapshot builds
2. **[Application Update](./platform-application-update.md)** - Run application updates across the platform

### For Release Quality Assurance

1. **[Release PR Check](./platform-release-pr-check.md)** - Learn about automated validation for release pull requests
2. **[Merge Queue Check](./platform-merge-queue-check.md)** - See how a queued pull request is validated before GitHub merges it

---

## 📚 Document Types

### Architecture Guides
Documentation covering the design, purpose, and implementation of major CI/CD components. These documents include:
- Purpose and scope
- Architecture overview with diagrams
- Detailed workflow descriptions
- Integration points
- Security considerations

### Workflow Documentation
Technical documentation for specific GitHub Actions workflows, including:
- Triggers and inputs
- Job definitions and steps
- Output specifications
- Configuration examples
- Usage instructions

---

## 🔄 Related Documentation

- **[kitfox-github CI Overview](../../CI.md)** - Reusable workflows, actions, and the secrets and variables the platform workflows need
- **[platform-lsp CI](https://github.com/folio-org/platform-lsp/blob/master/.github/CI.md)** - What stays in platform-lsp

---

## 📝 Document Maintenance

- Use clear, descriptive headings
- Include architecture diagrams where applicable
- Provide examples for workflows and configurations
- Keep technical details up to date with workflow changes

For questions or improvements to this documentation, please open an issue or submit a pull request.
