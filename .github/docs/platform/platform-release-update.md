# Platform Release Update

Reusable wrapper around the update of one platform branch. It serializes runs per branch, delegates the work to
[Platform Release Update Flow](platform-release-update-flow.md), then sends the Slack notifications and writes the run
summary. It documents [`platform-release-update.yml`](../../workflows/platform-release-update.yml).

## Trigger

- `workflow_call` from the platform-lsp [release scan](platform-release-scan.md), one call per matrix entry.

It has no `workflow_dispatch`; run the scan manually instead.

## Inputs

| Input | Type | Required/Default | Description |
|-------|------|------------------|-------------|
| `release_branch` | string | required | Branch to update |
| `update_branch` | string | `''` | Branch carrying the update PR; required when `need_pr` is `true` |
| `need_pr` | boolean | `true` | Deliver through a PR; `false` commits straight to `release_branch` |
| `pre_release` | string | `'false'` | `false`, `true` or `only`; validated by the flow |
| `descriptor_build_offset` | string | `''` | Digits; switches the platform version to build-number mode |
| `yarn_lock_update` | string | `'always'` | `always`, `on_package_change` or `never` |
| `skip_interface_validation` | boolean | `false` | Skip the inline registry validation of the direct-commit cadence |
| `dry_run` | boolean | `false` | Resolve and report without pushing or opening a PR |
| `enable_team_notification` | boolean | `true` | Also notify the team Slack channel |
| `pr_reviewers` | string | `''` | Comma-separated users or `<org>/<team>` |
| `pr_labels` | string | `''` | Comma-separated labels |

Outputs mirror the flow's outputs (update result, new version, diff reports, PR number and URL, merge queue state)
plus `notification_outcome`.

## Secrets and variables

Declared secrets, passed explicitly by the caller; values come from the calling repository's context.

| Name | Kind | Description |
|------|------|-------------|
| `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN` | secret, optional | Forwarded to the flow for component lookups |
| `EUREKA_CI_REVIEWER_APP_CLIENT_ID`, `EUREKA_CI_REVIEWER_APP_KEY` | secret, optional | Forwarded to the flow to request team reviewers on the update PR |
| `EUREKA_CI_SLACK_BOT_TOKEN` | secret, optional | Slack token; stays in this workflow |
| `vars.GENERAL_SLACK_NOTIF_CHANNEL` | variable | General channel; empty disables the general message |
| `SLACK_NOTIF_CHANNEL` | repository variable | Team channel, read through the REST API; if unreadable, no team message |
| `vars.FAR_URL` | variable | Read by the flow, see [its doc](platform-release-update-flow.md) |

## Permissions and tokens

- Workflow level: `contents: read`.
- `update` (calls the flow): `contents: write`, `pull-requests: write`; the calling job must grant both.
- `notify`: `contents: read`. `summarize`: `permissions: {}`.

Uses the caller's `github.token` only; no GitHub App token. Commits are authored by `eureka-ci[bot]`
([`commit-and-push-changes.yml`](../commit-and-push-changes.md)), PRs show `github-actions[bot]`.

## Design notes

- Concurrency group `platform-update-<repo>-<release-branch>` with no cancellation: two updates of the same branch
  never overlap, and a queued run is not dropped.
- `notify` runs when the platform was updated, the update failed, or the run was skipped because the update PR is
  in the merge queue. The skip is reported as a `skipped` (warning-coloured) notification, not a failure.
- `pr_created` is `true` when the flow created or updated the PR, despite its description.
- Only the Docker Hub secrets reach the flow; the Slack token is never passed further.

## Related

- [Platform Release Scan](platform-release-scan.md)
- [Platform Release Update Flow](platform-release-update-flow.md)
- [Platform Release PR Check](platform-release-pr-check.md)
- [Commit and Push Changes](../commit-and-push-changes.md)
- [Release Flow](release-flow.md)
