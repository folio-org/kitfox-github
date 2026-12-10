# Platform Post-Merge Flow

Deletes the update branch of a merged platform-lsp update pull request, so the next release update starts from a
clean branch. It publishes nothing and creates no release. Workflow:
[platform-post-merge-flow.yml](../../workflows/platform-post-merge-flow.yml).

## Trigger

The webhook listener dispatches it on `pull_request` `closed` events from platform-lsp. It can also be run by hand
with `workflow_dispatch`. Only the Kitfox team and org admins can run workflows in kitfox-github, so there is no
separate approval step.

## Inputs

| Input         | Type   | Required/Default | Description                                                                |
|---------------|--------|------------------|----------------------------------------------------------------------------|
| `repo_owner`  | string | required         | Owner of the repository of the pull request                                |
| `repo_name`   | string | required         | Repository of the pull request                                             |
| `pr_number`   | string | required         | Pull request number                                                        |
| `head_sha`    | string | required         | Head commit of the pull request (full SHA)                                 |
| `base_branch` | string | `''`             | Base branch; the value read from the pull request takes precedence         |
| `merged`      | string | `'false'`        | `true` when the pull request was merged                                    |

## Secrets and variables

| Name                          | Kind     | Used for                                           |
|-------------------------------|----------|----------------------------------------------------|
| `EUREKA_CI_APP_CLIENT_ID`     | variable | GitHub App client ID for the per-job tokens        |
| `EUREKA_CI_APP_KEY`           | secret   | GitHub App private key                             |
| `EUREKA_CI_SLACK_BOT_TOKEN`   | secret   | Slack notifications                                |
| `GENERAL_SLACK_NOTIF_CHANNEL` | variable | General Slack channel (optional)                   |

The team channel comes from the platform-lsp repository variable `SLACK_NOTIF_CHANNEL`, read through the App token.

## Permissions and tokens

The workflow default is `contents: read`; `github.token` is not used against platform-lsp. Every App token uses
owner `folio-org` and repositories `platform-lsp`:

| Job              | App token permissions                    | Used for                                      |
|------------------|------------------------------------------|-----------------------------------------------|
| `pre-check`      | `contents: read`, `pull-requests: read`  | Read the pull request and `update-config.yml` |
| `cleanup-branch` | `contents: write`                        | Delete the update branch                      |
| `notify`         | `actions-variables: read`                | Read the team Slack channel variable          |

## Configuration

Read from platform-lsp `master`:

```yaml
update_config:
  enabled: true
  update_branch_format: "<prefix>/{0}"
branches:
  - <release-branch>:
      enabled: true
      need_pr: true
```

Real values: [platform-lsp update-config.yml](https://github.com/folio-org/platform-lsp/blob/master/.github/update-config.yml);
schema: [Update Configuration Schema](../update-config.md).

## Design notes

- Only a merged pull request whose base branch has `need_pr: true` and whose head is exactly that branch's
  configured update branch is processed. Anything else is skipped and the run still succeeds, so ordinary pull
  requests produce no noise.
- The branch is deleted only while its tip still equals the merged head. The release update flow reuses the
  update branch, so a branch that moved on already carries the next update and is kept.
- A branch that no longer exists counts as done, so re-running the workflow is safe.
- `contents: write` is minted only in `cleanup-branch`; the rest of the workflow is read-only.
- Inputs are validated by pattern (repository fixed to platform-lsp, numeric PR, full SHA, safe branch characters,
  boolean `merged`) and passed to scripts through `env`. Invalid inputs send no notification.

## Related

- [Platform Release Update Flow](platform-release-update-flow.md)
- [Platform Release PR Check](platform-release-pr-check.md)
- [Platform Merge Queue Check](platform-merge-queue-check.md)
- [Update Configuration Schema](../update-config.md)
- [Platform CI Overview](README.md)
