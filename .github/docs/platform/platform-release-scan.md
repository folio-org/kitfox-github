# Platform Release Scan

The platform-lsp scheduler that keeps every configured platform branch up to date. It reads the branch list from
platform-lsp's `update-config.yml` and calls [Platform Release Update](platform-release-update.md) once per branch.
It documents [`release-scan.yml`](https://github.com/folio-org/platform-lsp/blob/master/.github/workflows/release-scan.yml)
in platform-lsp; everything it calls lives in kitfox-github.

## Trigger

- `workflow_dispatch`: started by the [Platform Update Router](platform-update-router.md) when a component or an
  application has a new version, or manually, with an optional dry run.
- `schedule`: daily, in platform-lsp, for anything the router missed.

All runs share one concurrency group: one scan runs, at most one waits, and a running scan is never cancelled. The run
name shows `[triggered]` for the router and `[manual]` for a person.

## Inputs

| Input | Type | Required/Default | Description |
|-------|------|------------------|-------------|
| `dry_run` | boolean | `false` | Manual runs only: resolve and report without committing or opening PRs. Scheduled runs always pass `false` |

## Secrets and variables

All of them must exist in platform-lsp (repository or organization level); they are passed explicitly, there is no
`secrets: inherit`.

| Name | Kind | Used by | Description |
|------|------|---------|-------------|
| `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN` | secret | update flow | Docker Hub lookups of Eureka component versions (optional) |
| `EUREKA_CI_SLACK_BOT_TOKEN` | secret | update wrapper | Slack notifications (optional) |
| `FAR_URL` | variable | update flow | Application registry base URL; must be `https://` |
| `GENERAL_SLACK_NOTIF_CHANNEL` | variable | update wrapper | General Slack channel; empty disables it |
| `SLACK_NOTIF_CHANNEL` | repository variable | update wrapper | Team Slack channel, looked up at run time |

## Permissions and tokens

- Workflow level: `permissions: {}`.
- `get-config`: `contents: read`.
- `update-branches`: `contents: write`, `pull-requests: write`; the called workflows can only narrow this.

The whole chain runs in the platform-lsp context with the platform-lsp `github.token`; no GitHub App key is involved.
Commits are authored by `eureka-ci[bot]` (set by
[`commit-and-push-changes.yml`](../commit-and-push-changes.md)), PRs show `github-actions[bot]`.

## Configuration

Read from platform-lsp `master` through the
[`get-update-config`](../../actions/get-update-config/README.md) action:

```yaml
update_config:
  enabled: true
  update_branch_format: <prefix>/{0}     # {0} = branch name
  labels: [<label>]
  pr_reviewers: [<org>/<team>]

branches:
  - <release-branch>:
      enabled: true
      need_pr: true                      # false = commit straight to the branch
      pre_release: "false"               # "false" | "true" | "only"
      descriptor_build_offset: "<n>"     # optional, build-number versioning
      yarn_lock_update: on_package_change  # always | on_package_change | never
      skip_interface_validation: false
```

A branch is put in the matrix only if it is `enabled` and exists in platform-lsp. Set `pre_release` on every branch:
an empty value reaches the flow as-is and fails its input validation.

Real values: [platform-lsp update-config.yml](https://github.com/folio-org/platform-lsp/blob/master/.github/update-config.yml);
schema: [Update Configuration Schema](../update-config.md).

## Design notes

- The configuration lookup and the branch matrix stay in this platform-lsp workflow instead of moving into
  kitfox-github: GitHub groups a run's jobs only by its top-level jobs, so each branch shows up as its own
  `Update <release-branch>` group in the platform-lsp run.
- `fail-fast: false` and `max-parallel: 3`: one broken branch does not stop the others.
- The `ruleset` block of the same file is not read here; it belongs to
  [Branch Ruleset Automation](../branch-ruleset-automation.md).

## Related

- [Platform Release Update](platform-release-update.md)
- [Platform Release Update Flow](platform-release-update-flow.md)
- [Platform Release PR Check](platform-release-pr-check.md)
- [Snapshot Flow](snapshot-flow.md)
- [Update Configuration Schema](../update-config.md)
