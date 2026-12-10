# Release Preparation (Flow)

Core per-application logic for release preparation: it cuts `<release-branch>` from the previous release branch
(or `snapshot`), resets the application template for the new cycle, registers the branch in `update-config.yml`
and uploads a result artifact for orchestrators.
Source: [release-preparation-flow.yml](../workflows/release-preparation-flow.yml).

## Trigger

`workflow_call` only, from two places:

- [release-preparation.yml](release-preparation.md), the public wrapper called from an app repository.
- The platform orchestrator in kitfox-github ([Platform Release Preparation](platform/platform-release-preparation.md)),
  which calls the flow directly in a per-application matrix: first with `dry_run: true` for every application,
  then for real only if all checks passed.

## Inputs

| Input                     | Type    | Default   | Description                                                                 |
|---------------------------|---------|-----------|-----------------------------------------------------------------------------|
| `app_name`                | string  | required  | Application name (`<app>`); also used in artifact names                     |
| `repo`                    | string  | required  | Target repository, `<org>/<app>`                                            |
| `previous_release_branch` | string  | required  | Source release branch, pattern `R<N>-<YYYY>`                                |
| `new_release_branch`      | string  | required  | Branch to create, pattern `R<N>-<YYYY>`; the run fails if it exists         |
| `use_snapshot_fallback`   | boolean | `false`   | Use `snapshot` as source when the previous release branch is missing        |
| `use_snapshot_version`    | boolean | `false`   | Declared but not used by any job                                            |
| `need_pr`                 | boolean | `true`    | Written as `need_pr` and `ruleset.enabled` of the new branch entry          |
| `prerelease_mode`         | string  | `"false"` | Written as `pre_release` of the new branch entry                            |
| `dry_run`                 | boolean | `false`   | Verify, compute and transform, but push nothing                             |

Outputs: `app_name`, `app_version`, `source_branch`, `commit_sha`, `failure_reason` (first failing job's reason).
Each run also uploads `result-<app>` (JSON with status, version, branches, failure reason, commit sha), which
orchestrators collect with the `result-*` pattern.

## Secrets and variables

| Name                      | Kind   | Required | Purpose                                                                  |
|---------------------------|--------|----------|--------------------------------------------------------------------------|
| `EUREKA_CI_APP_KEY`       | secret | no       | GitHub App private key, forwarded to the commit jobs                     |
| `EUREKA_CI_APP_CLIENT_ID` | var    | no       | GitHub App client id, read by the commit jobs when an App token is used  |

The secret is declared under `on.workflow_call.secrets` and must be passed explicitly. Only kitfox-github
orchestrators have it; app-repo callers leave it empty and never need it.

## Permissions and tokens

Workflow permissions: `contents: write`. Branch checks, checkout and version collection use `github.token`; the
application repositories are public, so this works from kitfox-github as well. Both commits go through
[commit-and-push-changes.yml](commit-and-push-changes.md) with `use_github_app` set when `repo` differs from
`github.repository`; only then is a GitHub App token minted (`vars.EUREKA_CI_APP_CLIENT_ID`,
`secrets.EUREKA_CI_APP_KEY`, `permission-contents: write`). Otherwise `github.token` is used. Commits are authored
by `eureka-ci[bot]`.

## Configuration

On the default branch the flow reads `.github/update-config.yml`, creating it from
`.github/templates/update-config.yml.template` of kitfox-github when missing, and appends the new branch unless an
entry for it already exists:

```yaml
branches:
  - <release-branch>:
      enabled: true
      need_pr: <need_pr>
      pre_release: "<prerelease_mode>"
      ruleset:
        enabled: <need_pr>
```

See [Update Configuration Schema](update-config.md).

## Design notes

- Version: with a previous release branch the new version is `<major+1>.0.0` of that branch. With the `snapshot`
  fallback it is `<major>.<minor+1>.<patch>` of `snapshot` when its major is ahead of the default branch, otherwise
  `<default-major+1>.0.0`.
- The `snapshot` branch must exist in every case, even when the previous release branch is found.
- In `application.template.json`, every module, UI module and dependency version becomes `^VERSION_<old-version>`
  with `preRelease: "false"`. The placeholder is deliberately unresolvable: teams must set real constraints before
  the release branch can build. `pom.xml` gets the new version through `mvn versions:set`.
- The release branch commit deletes `application.lock.json`, the `.github` directory and `<app>.template.json`, so
  the release branch carries only the template and pom; state files are regenerated by CI.
- The config commit to the default branch runs only after the release branch commit succeeded, so a failed cut
  never leaves a registered but missing branch.
- The update-config template is cloned from kitfox-github's default branch at run time, not from the ref the flow
  was called with.

## Related

- [Release Preparation](release-preparation.md)
- [Platform Release Preparation](platform/platform-release-preparation.md)
- [Commit and Push Changes](commit-and-push-changes.md)
- [Collect Application Version action](../actions/collect-app-version/README.md)
- [Update Configuration Schema](update-config.md)
