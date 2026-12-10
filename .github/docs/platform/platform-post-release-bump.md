# Platform Post-Release Bump

Run after a release branch is cut. For every application in scope it moves the `snapshot` branch to the next minor
development version (`<major>.<minor + 1>.0-SNAPSHOT`, derived from the release branch `pom.xml`), then refreshes
the dependency constraints in `application.template.json` that the bump made stale. Without it, snapshot builds
would publish under the same coordinates as the release. Workflow:
[platform-post-release-bump.yml](../../workflows/platform-post-release-bump.yml).

## Trigger

Manual `workflow_dispatch` only, after [Platform Release Preparation](platform-release-preparation.md) has cut
`<release-branch>`. Only the Kitfox team and org admins can run workflows in kitfox-github, so there is no separate
approval step.

## Inputs

| Input             | Type    | Required/Default | Description                                                          |
|-------------------|---------|------------------|----------------------------------------------------------------------|
| `release_branch`  | string  | required         | Release branch that was just cut; must match `^R[0-9]+-[0-9]{4}$`    |
| `additional_apps` | string  | `''`             | `app-*` repositories not in the platform descriptor to bump as well  |
| `excluded_apps`   | string  | `''`             | `app-*` repositories to leave out                                    |
| `dry_run`         | boolean | `false`          | Compute and report, but commit nothing and send no Slack message     |

App lists are comma, space or newline separated.

## Secrets and variables

| Name                          | Kind     | Used for                                                           |
|-------------------------------|----------|--------------------------------------------------------------------|
| `EUREKA_CI_APP_CLIENT_ID`     | variable | GitHub App client ID, read by the per-app flows                    |
| `EUREKA_CI_APP_KEY`           | secret   | GitHub App private key, passed explicitly to the per-app flows     |
| `EUREKA_CI_SLACK_BOT_TOKEN`   | secret   | Slack notification                                                 |
| `GENERAL_SLACK_NOTIF_CHANNEL` | variable | Slack channel for the aggregate message (skipped when unset)       |

## Permissions and tokens

- Workflow default: `contents: read`.
- `setup`: checks out platform-lsp at `<release-branch>` with the job's `github.token` and
  `persist-credentials: false`, to read `platform-descriptor.json`. No App token.
- `bump` and `dependency-refresh` (matrix, one leg per app): grant `contents: write` to the reusable flows
  [post-release-bump-flow](../post-release-bump-flow.md) and [dependency-refresh-flow](../dependency-refresh-flow.md).
  Each flow mints App tokens with owner `folio-org` and repositories `<app>` only; the commit is pushed by
  [commit-and-push-changes](../commit-and-push-changes.md) with an App token limited to `contents: write` on `<app>`.
- `collect-results`, `slack_notification`, `workflow-summary`: no App token.

## Design notes

- Scope is `(descriptor apps + additional_apps) - excluded_apps`, where descriptor apps are the `app-*` entries of
  `applications.required` and `applications.optional` on `<release-branch>`. Exclusion is applied last, so an
  excluded app cannot come back through `additional_apps`. An empty result fails the run.
- App names are validated against `^app-[a-z0-9-]+$` and the release branch by pattern; inputs reach scripts
  through `env`.
- The bump commits straight to `snapshot` rather than opening a pull request per app: the change is a mechanical
  one-line `pom.xml` edit fully determined by the release version.
- The bump is idempotent: an app whose `snapshot` version is already at or above the target is skipped, never
  downgraded. Re-running for failed apps only (via `additional_apps` / `excluded_apps`) is safe.
- `dependency-refresh` runs after `bump` even when some bump legs failed. It touches only
  `application.template.json` constraints whose major no longer matches the dependee's current `snapshot`
  version.
- Both matrices use `fail-fast: false` and `max-parallel: 10`; the concurrency group is keyed on the release branch,
  so the same release is never bumped twice in parallel.
- Per-app results travel as artifacts (`result-<app>`, `deprefresh-<app>`), aggregated by `collect-results` into
  one Slack message and the run summary.

## Related

- [Platform Release Preparation](platform-release-preparation.md)
- [Post-Release Bump Flow](../post-release-bump-flow.md)
- [Dependency Refresh Flow](../dependency-refresh-flow.md)
- [Commit and Push Changes](../commit-and-push-changes.md)
- [Platform CI Overview](README.md)
