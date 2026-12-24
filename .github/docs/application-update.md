# Application Update

Entry point for an application descriptor update. It runs [Application Update Flow](application-update-flow.md),
posts the result to Slack and writes a run summary. Source:
[`application-update.yml`](../workflows/application-update.yml).

Outputs (`workflow_call`): `update_result`, `updated`, `new_version`, `previous_version`, `updated_cnt`,
`updated_modules`, `pr_created`, `pr_url`, `commit_sha`, `failure_reason`, `error_category`, `is_infrastructure_error`,
`dependency_validation_bypassed`, `bypass_warning`, `notification_outcome`.

## Trigger

- `workflow_call` from an application repository (`app-<name>`): the scheduled update and the feature build of the
  app template call it for the repository they run in, one call per configured branch.
- `workflow_dispatch` in kitfox-github, to update any `app-<name>` repository by hand.

Runs for the same repository and branch are serialized and never cancelled. Caller pattern in an application repository:

```yaml
uses: folio-org/kitfox-github/.github/workflows/application-update.yml@master
with:
  app_name: ${{ github.event.repository.name }}
  repo: ${{ github.repository }}
  branch: <branch>
secrets:
  EUREKA_HEADER_KEY: ${{ secrets.EUREKA_HEADER_KEY }}
  EUREKA_HEADER_VALUE: ${{ secrets.EUREKA_HEADER_VALUE }}
  EUREKA_REGISTRY_S3_ACCESS_KEY_ID: ${{ secrets.EUREKA_REGISTRY_S3_ACCESS_KEY_ID }}
  EUREKA_REGISTRY_S3_SECRET_ACCESS_KEY: ${{ secrets.EUREKA_REGISTRY_S3_SECRET_ACCESS_KEY }}
  EUREKA_CI_SLACK_BOT_TOKEN: ${{ secrets.EUREKA_CI_SLACK_BOT_TOKEN }}
```

## Inputs

| Input                        | Required | Default   | Description                                                                 |
|------------------------------|----------|-----------|-----------------------------------------------------------------------------|
| `app_name`                   | Yes      | -         | Application name (`app-<name>`)                                             |
| `repo`                       | Yes      | -         | Target repository, `<org>/app-<name>`                                       |
| `branch`                     | Yes      | -         | Branch to update (`<branch>` or `<release-branch>`)                         |
| `update_branch`              | No       | `''`      | Branch that carries the update PR; used only with `need_pr`                 |
| `need_pr`                    | No       | `false`   | Deliver the update through a PR instead of a direct commit                  |
| `pre_release`                | No       | `'false'` | Pre-release mode (`true` / `only` / `false`); forwarded, not used by the flow |
| `workflow_run_number`        | No       | `''`      | Run number for the build suffix; falls back to `github.run_number`          |
| `descriptor_build_offset`    | No       | `''`      | Offset added to the run number to form the build number                     |
| `rely_on_FAR`                | No       | `false`   | Validate dependencies against FAR instead of the platform descriptor        |
| `dry_run`                    | No       | `false`   | Generate and validate only: no push, no PR, no Slack message                |
| `pr_reviewers`               | No       | `''`      | Comma-separated reviewers: users or `<org>/<team>`                          |
| `pr_labels`                  | No       | `''`      | Comma-separated PR labels                                                   |
| `skip_interface_validation`  | No       | `false`   | Skip module interface integrity validation                                  |
| `skip_dependency_validation` | No       | `'false'` | `false` = run and block, `true` = skip, `bypass` = run and only warn        |
| `publish`                    | No       | `true`    | Deprecated, ignored                                                         |
| `build_number`               | No       | `''`      | Explicit build suffix (for example a commit hash); overrides offset and run number |

## Secrets and variables

Secrets are declared under `on.workflow_call.secrets`, all optional. Callers must pass each one explicitly;
`secrets: inherit` is not used. On `workflow_dispatch` they resolve from kitfox-github itself.

| Name                                       | Kind   | Purpose                                                                   |
|--------------------------------------------|--------|---------------------------------------------------------------------------|
| `EUREKA_HEADER_KEY` / `EUREKA_HEADER_VALUE` | secret | Security header for module registry requests made by the generator        |
| `EUREKA_REGISTRY_S3_ACCESS_KEY_ID` / `EUREKA_REGISTRY_S3_SECRET_ACCESS_KEY` | secret | Read-only key for the generator's S3 fallback module registry |
| `EUREKA_CI_SLACK_BOT_TOKEN`                | secret | Slack notifications; used here, not forwarded to the flow                 |
| `EUREKA_CI_REVIEWER_APP_CLIENT_ID` / `EUREKA_CI_REVIEWER_APP_KEY` | secret | Reviewer GitHub App client ID and key, forwarded to the flow to request team reviewers |
| `EUREKA_CI_APP_KEY`                        | secret | GitHub App private key; kitfox-github dispatch only, never available in app repositories |
| `EUREKA_CI_APP_CLIENT_ID`                  | var    | GitHub App client ID (with the key above)                                 |
| `FAR_URL`                                  | var    | FAR base URL, read by the flow for validation                             |
| `SLACK_NOTIF_CHANNEL`                      | var    | Team channel of the calling repository; optional                          |
| `GENERAL_SLACK_NOTIF_CHANNEL`              | var    | Shared channel; optional                                                  |

## Permissions and tokens

The workflow requests `contents`, `pull-requests` and `issues` at `write`; the calling job must grant at least that.

The flow gets `use_github_app: repo != github.repository`. Called from an application repository for itself, this is
`false` and everything runs with `github.token`. Dispatched in kitfox-github for another repository, a GitHub App token
is created from `vars.EUREKA_CI_APP_CLIENT_ID` and `secrets.EUREKA_CI_APP_KEY`, limited to the target repository and
the `permission-*` scopes it needs. Commits are authored by `eureka-ci[bot]` in both cases; PRs opened with
`github.token` show `github-actions[bot]`.

## Design notes

- A Slack message is sent only when modules changed or the update failed, never on a dry run. Infrastructure errors
  skip the team channel and go to the shared channel only. Slack failures do not fail the run.
- The workflow does not publish to FAR: [Post-Update Flow](post-update-flow.md) publishes the committed descriptor
  once it lands. `publish` stays declared so existing callers keep working.
- The flow is referenced by local path, so it always runs from the same ref as this workflow.
- Branch settings come from the caller (the app template maps `update-config.yml` to inputs); this workflow does not
  read the file.

## Related

- [Application Update Flow](application-update-flow.md)
- [Post-Update Flow](post-update-flow.md)
- [Commit and Push Changes](commit-and-push-changes.md)
- [Update Configuration Schema](update-config.md)
