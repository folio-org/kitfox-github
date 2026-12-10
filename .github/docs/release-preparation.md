# Release Preparation

Public reusable workflow that prepares one application repository for a new release cycle. It calls
[release-preparation-flow.yml](../workflows/release-preparation-flow.yml) for the actual work and adds Slack
notifications and a run summary on top. Source: [release-preparation.yml](../workflows/release-preparation.yml).

## Trigger

`workflow_call` from an application repository (`<app>`), typically a manually dispatched workflow owned by the
team. The platform orchestrator in kitfox-github does not use this wrapper; it calls the flow directly in a matrix
(see [release-preparation-flow.md](release-preparation-flow.md)).

Minimal caller in an app repository:

```yaml
uses: folio-org/kitfox-github/.github/workflows/release-preparation.yml@master
with:
  app_name: ${{ github.event.repository.name }}
  repo: ${{ github.repository }}
  previous_release_branch: <previous-release-branch>
  new_release_branch: <release-branch>
secrets:
  EUREKA_CI_SLACK_BOT_TOKEN: ${{ secrets.EUREKA_CI_SLACK_BOT_TOKEN }}
```

The calling job must grant `contents: write`.

## Inputs

| Input                     | Type    | Default   | Description                                                                 |
|---------------------------|---------|-----------|-----------------------------------------------------------------------------|
| `app_name`                | string  | required  | Application name (`<app>`)                                                  |
| `repo`                    | string  | required  | Target repository, `<org>/<app>`                                            |
| `previous_release_branch` | string  | required  | Release branch to branch from, pattern `R<N>-<YYYY>`                        |
| `new_release_branch`      | string  | required  | Release branch to create, pattern `R<N>-<YYYY>`; must not exist yet         |
| `use_snapshot_fallback`   | boolean | `false`   | Branch from `snapshot` when the previous release branch does not exist      |
| `use_snapshot_version`    | boolean | `false`   | Passed through to the flow; the flow does not currently use it              |
| `need_pr`                 | boolean | `true`    | Value written to the new branch entry in `update-config.yml`                |
| `prerelease_mode`         | string  | `"false"` | Pre-release mode written to the new branch entry: `"false"`, `"true"`, `"only"` |
| `dry_run`                 | boolean | `false`   | Run all checks and transforms without pushing; notifications are skipped   |

Outputs: `preparation_result`, `app_name`, `app_version`, `source_branch`, `commit_sha`, `failure_reason`,
`notification_outcome`.

## Secrets and variables

Secrets are declared under `on.workflow_call.secrets`; callers pass them explicitly (no `secrets: inherit`).

| Name                          | Kind   | Required | Purpose                                                                  |
|-------------------------------|--------|----------|--------------------------------------------------------------------------|
| `EUREKA_CI_SLACK_BOT_TOKEN`   | secret | no       | Slack bot token for the notification job                                |
| `EUREKA_CI_APP_KEY`           | secret | no       | GitHub App private key, forwarded to the flow; see below                |
| `SLACK_NOTIF_CHANNEL`         | var    | no       | Team channel; the team notification is skipped when empty               |
| `GENERAL_SLACK_NOTIF_CHANNEL` | var    | no       | General channel; the general notification is skipped when empty         |

Variables resolve in the caller's context (app repository or organization). `EUREKA_CI_APP_KEY` is never available
in app repositories; it is passed only by kitfox-github orchestrators.

## Permissions and tokens

Workflow permissions: `contents: write`. Reads (branch checks, checkout, version collection) always use
`github.token`. Commits use `github.token` when `repo` equals `github.repository`, which is the normal app-repo case.
A GitHub App token is minted only when the target repository differs from `github.repository` (`use_github_app`),
with client id `vars.EUREKA_CI_APP_CLIENT_ID`, key `secrets.EUREKA_CI_APP_KEY` and `permission-contents: write`.
Commits are authored by `eureka-ci[bot]`.

## Configuration

The flow adds the new release branch to `.github/update-config.yml` on the default branch. See
[release-preparation-flow.md](release-preparation-flow.md#configuration) and
[Update Configuration Schema](update-config.md).

## Design notes

- Concurrency group is per target repository, without cancellation, so two preparations of the same `<app>`
  never interleave.
- Notifications are best effort (`continue-on-error`); a Slack failure does not fail the run, and its outcome is
  reported in `notification_outcome` and the summary.
- The workflow carries no authorization logic. Restricting who may prepare a release is the caller's job.

## Related

- [Release Preparation Flow](release-preparation-flow.md)
- [Platform Release Preparation](platform/platform-release-preparation.md)
- [Commit and Push Changes](commit-and-push-changes.md)
- [Update Configuration Schema](update-config.md)
