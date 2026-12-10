# Dependency Refresh (Flow)

Per-application worker that refreshes application dependency constraints in `application.template.json` on a target
branch after a post-release bump. A constraint is rewritten only when it no longer matches the major version of the
dependee application on the same branch.
Source: [dependency-refresh-flow.yml](../workflows/dependency-refresh-flow.yml).

## Trigger

`workflow_call` only, from the platform post-release bump orchestrator in kitfox-github
([Platform Post-Release Bump](platform/platform-post-release-bump.md)). It runs as a per-application matrix after the
bump phase, so every dependee's `pom.xml` already carries its new snapshot version.

## Inputs

| Input           | Type    | Default      | Description                                                        |
|-----------------|---------|--------------|--------------------------------------------------------------------|
| `app_name`      | string  | required     | Application name (`<app>`); scopes the App token and names artifacts |
| `repo`          | string  | required     | Target repository, `<org>/<app>`; used for the commit              |
| `target_branch` | string  | `"snapshot"` | Branch whose template is refreshed and whose dependee poms are read |
| `dry_run`       | boolean | `false`      | Detect and rewrite, but do not push                                |

The result artifact `deprefresh-<app>` holds `status` (`success`, `skipped`, `failed`), `refreshed_constraints`
(`dep`, `old`, `new` per entry), `commit_sha`, `failure_reason` and `skipped_reason`. Its name space is separate from
the bump phase's `result-*` artifacts so the orchestrator can collect both.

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
`permission-*` inputs, and uses it for preflight, template and dependee reads. The commit goes through
[commit-and-push-changes.yml](commit-and-push-changes.md) with `use_github_app: true` regardless of the repository,
which mints its own token with `permission-contents: write`. Commits are authored by `eureka-ci[bot]`, which must be a
bypass actor of the target branch ruleset.

## Design notes

- Only dependencies named `app-*` with a caret constraint of the form `^<major>.<minor>.<patch>[-SNAPSHOT[.<n>]]` are
  considered; anything else is left untouched with a warning.
- Stale means the constraint's major differs from the dependee's current major. The new constraint is
  `^<dep-major>.<dep-minor>.0-SNAPSHOT`, so a rerun does nothing until the dependee crosses a major again.
- A dependee whose `pom.xml` cannot be read or parsed is skipped with a warning, not failed.
- No stale entries resolves to `skipped` with reason `no_stale_deps` and no commit.
- Preflight, template fetch and dependee reads address `folio-org/<app>` directly; `repo` is used only for the
  commit.
- Only `application.template.json` is edited; `<app>.template.json`, module and UI module versions are out of scope.

Failure reasons: `target_branch_missing`, `template_missing`, `template_parse_failed`, `dep_version_read_failed`,
`template_edit_no_op`, `commit_failed`.

## Related

- [Post-Release Bump (Flow)](post-release-bump-flow.md)
- [Platform Post-Release Bump](platform/platform-post-release-bump.md)
- [Commit and Push Changes](commit-and-push-changes.md)
- [Collect Application Version action](../actions/collect-app-version/README.md)
