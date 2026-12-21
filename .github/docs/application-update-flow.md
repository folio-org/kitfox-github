# Application Update Flow

Core of an application update: it regenerates the descriptor from `application.template.json`, validates it, and
commits the state file (`application.lock.json`, plus `pom.xml` when the version was bumped) directly or through an
update PR. Source: [`application-update-flow.yml`](../workflows/application-update-flow.yml).

Outputs: `updated`, `updated_modules`, `updated_cnt`, `previous_version`, `new_version`, `commit_sha`, `pr_created`,
`pr_updated`, `pr_number`, `pr_url`, `successful_reviewers`, `failed_reviewers`, `app_descriptor_url`,
`app_descriptor_file_name`, plus failure details (`failure_reason`, `error_category`, `is_infrastructure_error`,
`dependency_validation_bypassed`, `bypass_warning`).

## Trigger

`workflow_call` only:

- [Application Update](application-update.md), for one application and branch.
- [Platform Application Update](platform/platform-application-update.md), as a matrix over applications, with
  `use_github_app: true`.

## Inputs

| Input                        | Required | Default   | Description                                                                 |
|------------------------------|----------|-----------|-----------------------------------------------------------------------------|
| `app_name`                   | Yes      | -         | Application name (`app-<name>`)                                             |
| `repo`                       | Yes      | -         | Target repository, `<org>/app-<name>`                                       |
| `branch`                     | Yes      | -         | Branch to update; the PR base in PR mode                                    |
| `update_branch`              | No       | `''`      | Branch that carries the update PR; used only with `need_pr`                 |
| `need_pr`                    | No       | `false`   | Deliver the update through a PR instead of a direct commit                  |
| `workflow_run_number`        | Yes      | -         | Run number used for the build suffix                                        |
| `descriptor_build_offset`    | No       | `''`      | Offset added to the run number                                              |
| `rely_on_FAR`                | No       | `false`   | Validate dependencies against FAR instead of the platform descriptor        |
| `pre_release`                | No       | `'false'` | Pre-release mode (`true` / `only` / `false`); accepted, not used by any job |
| `dry_run`                    | No       | `false`   | Commit locally without pushing; no PR                                       |
| `use_github_app`             | No       | `false`   | Use the GitHub App token; only when the target repository differs from the caller |
| `pr_reviewers`               | No       | `''`      | Comma-separated reviewers: users or `<org>/<team>`                          |
| `pr_labels`                  | No       | `''`      | Comma-separated PR labels                                                   |
| `skip_interface_validation`  | No       | `false`   | Skip module interface integrity validation                                  |
| `skip_dependency_validation` | No       | `'false'` | `false` = run and block, `true` = skip, `bypass` = run and only warn        |
| `publish`                    | No       | `true`    | Deprecated, ignored                                                         |
| `build_number`               | No       | `''`      | Explicit build suffix; overrides offset and run number                      |

## Secrets and variables

Secrets are declared under `on.workflow_call.secrets`, all optional; callers must pass them explicitly.

| Name                                       | Kind   | Purpose                                                                   |
|--------------------------------------------|--------|---------------------------------------------------------------------------|
| `EUREKA_HEADER_KEY` / `EUREKA_HEADER_VALUE` | secret | Security header for module registry requests made by the generator        |
| `EUREKA_REGISTRY_S3_ACCESS_KEY_ID` / `EUREKA_REGISTRY_S3_SECRET_ACCESS_KEY` | secret | Read-only key for the generator's S3 fallback module registry; exported as `AWS_*` in the generation job only |
| `EUREKA_CI_APP_KEY`                        | secret | GitHub App private key; needed only with `use_github_app`                 |
| `EUREKA_CI_APP_CLIENT_ID`                  | var    | GitHub App client ID; needed only with `use_github_app`                   |
| `EUREKA_CI_REVIEWER_APP_KEY`               | secret | Private key of the reviewer GitHub App, which only requests team reviewers on the update PR |
| `EUREKA_CI_REVIEWER_APP_CLIENT_ID`         | var    | Client ID of the reviewer GitHub App                                      |
| `FAR_URL`                                  | var    | FAR base URL for validation and `app_descriptor_url`                       |

## Permissions and tokens

The workflow requests `contents`, `pull-requests` and `issues` at `write`. Checkout, template fetch and version reads
always use `github.token`. With `use_github_app`, commits go through
[Commit and Push Changes](commit-and-push-changes.md) with an App token, and the PR job creates its own App token from `vars.EUREKA_CI_APP_CLIENT_ID` and
`secrets.EUREKA_CI_APP_KEY`, limited to the target repository with `permission-contents`, `permission-pull-requests`,
`permission-issues` (`write`) and `permission-members` (`read`). Without it, `github.token` is used. Commits are
authored by `eureka-ci[bot]`; PRs opened with `github.token` show `github-actions[bot]`.

Team reviewers are requested with a token of the reviewer GitHub App (`vars.EUREKA_CI_REVIEWER_APP_CLIENT_ID`,
`secrets.EUREKA_CI_REVIEWER_APP_KEY`), limited to the target repository with `permission-pull-requests: write` and
`permission-members: read`, because `github.token` cannot see organization teams. Without the key, or when the App is
not installed on the repository, `github.token` is used, team requests land in `failed_reviewers`, and the update
continues. With `use_github_app`, the Eureka CI App token requests them.

## Design notes

- Direct mode (`need_pr` false or no `update_branch`): generate, validate, commit to `<branch>`. PR mode: commit to
  `update_branch` (created from `<branch>` when missing), then create or update the PR; validation is left to the PR
  checks.
- An existing `update_branch` without an open PR is treated as an orphan and fails the run; delete the branch to
  recover.
- When the update branch already exists, the template is read from `<branch>`, so template edits there reach the open
  PR.
- Opening a new update PR bumps the patch version in `pom.xml` (only when `application.lock.json` exists).
- Build suffix precedence: `build_number`, then offset plus run number, then run number.
- If the regenerated update branch no longer differs from `<branch>`, the stale PR is closed and its branch deleted.
- No FAR publish here: application repositories never hold the FAR write credential;
  [Post-Update Flow](post-update-flow.md) publishes after the commit lands.
- A JSON result artifact (`result-<app>-<branch>`) is uploaded for aggregating callers such as the platform update.

## Related

- [Application Update](application-update.md)
- [Commit and Push Changes](commit-and-push-changes.md)
- [Post-Update Flow](post-update-flow.md)
- [Generate Application Descriptor](../actions/generate-application-descriptor/README.md)
- [Validate Application](../actions/validate-application/README.md)
- [Create PR](../actions/create-pr/README.md), [Update PR](../actions/update-pr/README.md)
