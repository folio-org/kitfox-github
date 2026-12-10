# Platform Application Update

Runs the application update for every `app-*` repository that a platform branch lists. The platform descriptor of the
chosen branch supplies the application list; each application's own update configuration decides which of its
branches are updated and how. Every application branch goes through the shared
[application update flow](../application-update-flow.md).

Workflow: [platform-application-update.yml](../../workflows/platform-application-update.yml)

## Trigger

Manual `workflow_dispatch` in kitfox-github. Only Kitfox and org admins can run workflows there, so there is no
separate approval step. One run per platform branch at a time (concurrency group per `platform_branch`).

## Inputs

| Input             | Required | Default | Description                                                          |
|-------------------|----------|---------|----------------------------------------------------------------------|
| `platform_branch` | yes      |         | platform-lsp branch whose `platform-descriptor.json` lists the apps  |
| `dry_run`         | no       | `false` | Resolve and validate updates without committing or opening PRs       |

## Secrets and variables

All live in kitfox-github.

| Name                                   | Kind     | Used for                                                       |
|----------------------------------------|----------|----------------------------------------------------------------|
| `EUREKA_CI_APP_KEY`                    | secret   | GitHub App private key, passed to the application update flow  |
| `EUREKA_CI_APP_CLIENT_ID`              | variable | GitHub App client ID, read by the application update flow      |
| `EUREKA_HEADER_KEY`                    | secret   | Request header name for descriptor generation, passed through  |
| `EUREKA_HEADER_VALUE`                  | secret   | Request header value for descriptor generation, passed through |
| `EUREKA_REGISTRY_S3_ACCESS_KEY_ID`     | secret   | S3 application registry access, passed through                 |
| `EUREKA_REGISTRY_S3_SECRET_ACCESS_KEY` | secret   | S3 application registry access, passed through                 |
| `EUREKA_CI_SLACK_BOT_TOKEN`            | secret   | Summary Slack notification                                     |
| `GENERAL_SLACK_NOTIF_CHANNEL`          | variable | Channel for the summary notification                           |

The five flow secrets are passed explicitly to [application-update-flow](../application-update-flow.md); there is no
`secrets: inherit`.

## Permissions and tokens

- Workflow default is `contents: read`; only the update job grants `contents`, `pull-requests` and `issues` write to
  the called flow.
- The platform-lsp checkout and the config reads use `github.token` (public repositories, read only).
- Writes to `app-*` repositories use `use_github_app: true`: the flow mints a token from `vars.EUREKA_CI_APP_CLIENT_ID`
  and `secrets.EUREKA_CI_APP_KEY`, scoped to the org owner, the one application repository, and
  `permission-contents/pull-requests/issues: write`. Commits are authored by `eureka-ci[bot]`.

## Configuration

Read from `.github/update-config.yml` on the default branch of each application repository (not from platform-lsp):

```yaml
update_config:
  enabled: <true|false>
  update_branch_format: <prefix>/{0}
  labels: [<label>]
  pr_reviewers: [<org>/<team>]
branches:
  - <branch>:
      enabled: <true|false>
      need_pr: <true|false>
      pre_release: "<false|true|only>"
      descriptor_build_offset: "<digits>"
      rely_on_FAR: <true|false>
```

Schema: [Update Configuration Schema](../update-config.md).

## Design notes

- `platform_branch` selects only the application list. Each application then updates every enabled branch of its
  own config that exists in its repository, not only the branch named like `platform_branch`.
- `platform_branch` is checked against a plain branch-name pattern (no `..`) before it reaches checkout.
- An application with `update_config.enabled: false` is listed as disabled in the summary and skipped.
- Application branches run in parallel with `fail-fast: false`; one failing application does not stop the others.
  Slack and the run summary report per application and branch, with PR or commit links.
- Dry run skips the result collection and Slack notification.

## Related

- [Application Update Flow](../application-update-flow.md)
- [Update Configuration Schema](../update-config.md)
- [Snapshot Flow](snapshot-flow.md), [Release Flow](release-flow.md)
