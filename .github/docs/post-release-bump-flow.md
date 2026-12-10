# Post-Release Bump (Flow)

Per-application worker that moves the snapshot line past a release: it reads the version on `<release-branch>` and
bumps the `pom.xml` version on the target branch to the next minor snapshot. Source:
[post-release-bump-flow.yml](../workflows/post-release-bump-flow.yml).

## Trigger

`workflow_call` only, from the platform post-release bump orchestrator in kitfox-github
([Platform Post-Release Bump](platform/platform-post-release-bump.md)), as a per-application matrix. The
[dependency refresh](dependency-refresh-flow.md) phase runs after it in the same orchestrator.

## Inputs

| Input            | Type    | Default      | Description                                                       |
|------------------|---------|--------------|-------------------------------------------------------------------|
| `app_name`       | string  | required     | Application name (`<app>`); scopes the App token and names artifacts |
| `repo`           | string  | required     | Target repository, `<org>/<app>`                                  |
| `release_branch` | string  | required     | Release branch to read the base version from, pattern `R<N>-<YYYY>` |
| `target_branch`  | string  | `"snapshot"` | Branch to bump                                                    |
| `dry_run`        | boolean | `false`      | Compute and edit, but do not push                                 |

The result artifact `result-<app>` holds `status` (`success`, `skipped`, `failed`), `release_branch_version`,
`previous_snapshot_version`, `new_snapshot_version`, `commit_sha`, `failure_reason` and `skipped_reason`.

## Secrets and variables

| Name                      | Kind   | Required | Purpose                       |
|---------------------------|--------|----------|-------------------------------|
| `EUREKA_CI_APP_KEY`       | secret | yes      | GitHub App private key        |
| `EUREKA_CI_APP_CLIENT_ID` | var    | yes      | GitHub App client id          |

The secret is declared under `on.workflow_call.secrets` as optional, but the token step fails without it. The
orchestrator passes it explicitly; the variable resolves in kitfox-github.

## Permissions and tokens

Workflow permissions: `contents: write`. The prepare job mints a GitHub App token
(`vars.EUREKA_CI_APP_CLIENT_ID`, `secrets.EUREKA_CI_APP_KEY`) scoped to the single repository `<app>`, without
`permission-*` inputs, and uses it for preflight, version reads and checkout. The commit goes through
[commit-and-push-changes.yml](commit-and-push-changes.md) with `use_github_app: true` regardless of the repository,
which mints its own token with `permission-contents: write`. Commits are authored by `eureka-ci[bot]`, which must be a
bypass actor of the target branch ruleset.

## Design notes

- Target version is `<release-major>.<release-minor+1>.0-SNAPSHOT`. A release branch whose version is itself a
  snapshot fails the run (`pom_invalid_release_version`).
- Idempotent: when the target branch is already at or above the target version, the run resolves to `skipped` with
  reason `already_at_or_above_target`. The snapshot line is never downgraded.
- Only the first `<version>` element of `pom.xml` is rewritten. `application.template.json` takes its version from
  the pom, so no second file is edited.
- Versions are read through the [collect-app-version](../actions/collect-app-version/README.md) action, which uses
  the Contents API rather than Maven.
- Preflight addresses `folio-org/<app>` directly; a missing target branch is reported as `snapshot_branch_missing`
  whatever `target_branch` is.

Failure reasons: `release_branch_missing`, `snapshot_branch_missing`, `pom_release_read_failed`,
`pom_invalid_release_version`, `pom_snapshot_read_failed`, `pom_edit_no_op`, `commit_failed`.

## Related

- [Platform Post-Release Bump](platform/platform-post-release-bump.md)
- [Dependency Refresh (Flow)](dependency-refresh-flow.md)
- [Release Preparation (Flow)](release-preparation-flow.md)
- [Commit and Push Changes](commit-and-push-changes.md)
