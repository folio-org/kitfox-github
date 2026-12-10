# Application Update Router

Starts the update of the applications that contain a module as soon as the module publishes a new version. Source:
[`application-update-router.yml`](../workflows/application-update-router.yml).

Without it an application waits for its own schedule, which remains the fallback for a missed event.

## Trigger

`workflow_dispatch`, dispatched by the GitHub App webhook listener when a module's CI run succeeds on its default
branch or on a release tag. The repositories, branches and CI workflow files are listed in the `workflow_run` mapping of
[`github_events_config.json`](../../gh-app-webhook-listener/terraform/environments/github_events_config.json).

A manual dispatch with the same inputs repeats a missed event.

## Inputs

| Input               | Required | Default | Description                                                      |
|---------------------|----------|---------|------------------------------------------------------------------|
| `source_repository` | Yes      | -       | Module repository, without the owner                             |
| `run_id`            | Yes      | -       | ID of the module's CI run                                        |
| `dry_run`           | No       | `false` | Report the matched applications without starting their update    |

## Secrets and variables

| Name                      | Kind   | Purpose                                             |
|---------------------------|--------|-----------------------------------------------------|
| `EUREKA_CI_APP_KEY`       | secret | GitHub App private key, starts the update           |
| `EUREKA_CI_APP_CLIENT_ID` | var    | GitHub App client ID                                |

## Permissions and tokens

The lookup job reads public data with `github.token` (`contents: read`) and gets no secrets. The update job has no
`github.token` permissions; it uses a GitHub App token limited to one application repository with
`permission-actions: write`.

## Configuration

An application is updated when both are true for one of its branches:

- the branch is enabled in the application's `.github/update-config.yml`, see
  [Update Configuration Schema](update-config.md);
- the branch's `application.template.json` lists the module, and its `preRelease` value admits the build:

| Module build   | `preRelease` values that match  |
|----------------|---------------------------------|
| default branch | `only`, `true`, not set         |
| release tag    | `false`, `true`, not set        |

## Design notes

- **A successful run is not enough.** Some successful runs skip publishing, so the router looks for a successful
  module descriptor job in the run.
- **The module name comes from the repository name:** `ui-<name>` is `folio_<name>`, `stripes-<name>` is
  `folio_stripes-<name>`, and the others are used as is. A repository that does not follow this needs an entry in the
  workflow.
- **The whole application is updated.** The router starts the application's update scheduler, which checks every enabled
  branch. Repeated dispatches are safe: the scheduler runs one update at a time.
- **Disabled schedulers.** One disabled by GitHub for inactivity is enabled again and started. One disabled manually is
  left alone.

## Related

- [Application Update](application-update.md)
- [Post-Update Flow](post-update-flow.md)
- [Update Configuration Schema](update-config.md)
