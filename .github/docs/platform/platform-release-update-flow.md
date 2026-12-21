# Platform Release Update Flow

The engine behind [Platform Release Update](platform-release-update.md). For one platform branch it resolves the
versions in `platform-descriptor.template.json`, writes `platform-descriptor.json`, keeps `package.json` and `yarn.lock`
in step, then commits and, in the PR cadence, opens or updates the update PR. It documents
[`platform-release-update-flow.yml`](../../workflows/platform-release-update-flow.yml).

## Trigger

- `workflow_call` from [`platform-release-update.yml`](platform-release-update.md), with `repo` set to the calling
  repository. No other caller and no `workflow_dispatch`.

## Inputs

| Input | Type | Required/Default | Description |
|-------|------|------------------|-------------|
| `repo` | string | required | `<org>/<repo>`; must be the calling repository (see Design notes) |
| `release_branch` | string | required | Branch to update |
| `update_branch` | string | `''` | Head of the update PR; required when `need_pr` is `true` |
| `need_pr` | boolean | `true` | PR cadence; `false` is the direct-commit cadence |
| `pre_release` | string | `'false'` | `false`, `true` or `only`; validated only |
| `descriptor_build_offset` | string | `''` | Digits; version becomes `<template version>.<offset + run number>` |
| `yarn_lock_update` | string | `'always'` | `always` re-resolves the lock, `on_package_change` follows `package.json`, `never` skips |
| `skip_interface_validation` | boolean | `false` | Skip the inline registry validation (direct-commit cadence only) |
| `workflow_run_number` | string | required | Caller's run number, used for build-number versions |
| `dry_run` | boolean | `false` | No push, no PR |
| `pr_reviewers`, `pr_labels` | string | `''` | Comma-separated, applied to the update PR |
| `node_version` | string | `'22.x'` | Node.js for `yarn install` |

## Secrets and variables

| Name | Kind | Description |
|------|------|-------------|
| `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN` | secret, optional | Docker Hub lookups of Eureka component versions |
| `EUREKA_CI_REVIEWER_APP_KEY` | secret, optional | Private key of the reviewer GitHub App, which only requests team reviewers on the update PR |
| `vars.EUREKA_CI_REVIEWER_APP_CLIENT_ID` | variable | Client ID of the reviewer GitHub App |
| `vars.FAR_URL` | variable | Application registry base URL; must match `https://<host>[:port][/path]` |

All come from the calling repository's context.

## Permissions and tokens

| Job | Permissions |
|-----|-------------|
| `determine-source-branch` | `contents: read`, `pull-requests: read` |
| `update-platform-descriptor`, `update-stripes-components`, `generate-reports`, `validate-platform` | `contents: read` |
| `commit-changes` | `contents: write` |
| `manage-pr` | `contents: read`, `pull-requests: write` |

Everything uses the caller's `github.token`; checkouts set `persist-credentials: false`. Commits are authored by
`eureka-ci[bot]` ([`commit-and-push-changes.yml`](../commit-and-push-changes.md)), PRs show `github-actions[bot]`.

Team reviewers are requested with a token of the reviewer GitHub App (`vars.EUREKA_CI_REVIEWER_APP_CLIENT_ID`,
`secrets.EUREKA_CI_REVIEWER_APP_KEY`), limited to the target repository with `permission-pull-requests: write` and
`permission-members: read`, because `github.token` cannot see organization teams. Without the key, or when the App is
not installed on the repository, `github.token` is used, team requests land in `failed_reviewers`, and the update
continues.

## Design notes

- One flow for every branch. The PR and direct-commit cadences differ only in inputs: `need_pr`,
  `descriptor_build_offset`, `yarn_lock_update`, `skip_interface_validation`.
- The template on the branch being updated is the only resolution input; a missing template fails the run. The
  release channel is `preRelease` on each template entry, so the branch-level `pre_release` is validated and unused.
- A template that still carries release-preparation placeholders is skipped quietly (`valid=false`, exit 0) instead
  of failing on every scan. A branch without `platform-descriptor.json` gets one built from the template.
- While an update PR is open, the version is calculated from the release branch's descriptor, so repeated scans
  do not keep incrementing it. A `package.json`-only change bumps the platform version like a descriptor change.
- The PR cadence is validated by [Platform Release PR Check](platform-release-pr-check.md); the direct-commit cadence
  runs `validate-platform` inline and does not push when it fails.
- Inputs and `FAR_URL` are checked against patterns before any work; values reach scripts through `env`, and
  `yarn install` runs with `--ignore-scripts`.
- `repo` must equal the calling repository: `commit-and-push-changes.yml` switches to a GitHub App token when they
  differ, but this flow passes it no App key.

### Update PR in the merge queue

GitHub locks the head branch of a PR while it is in a merge queue, so a push to `<update-branch>` is rejected.

- `determine-source-branch` reports `in_merge_queue`; the rest of the flow is skipped and the run succeeds with
  `merge_queue_locked=true`.
- If the PR is enqueued between that check and the push, `commit-changes` turns the rejected push into the same skip
  and `manage-pr` does not run.
- Nothing is lost: versions are resolved from live sources, so the first run after the entry clears applies them.

## Related

- [Platform Release Update](platform-release-update.md)
- [Platform Release Scan](platform-release-scan.md)
- [Platform Release PR Check](platform-release-pr-check.md)
- [Platform Post-Merge Flow](platform-post-merge-flow.md)
- [Snapshot Flow](snapshot-flow.md)
- [Commit and Push Changes](../commit-and-push-changes.md)
