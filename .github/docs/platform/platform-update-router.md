# Platform Update Router

Starts the platform update as soon as a new version of something the platform contains is available: a Eureka component
or an application. Source: [`platform-update-router.yml`](../../workflows/platform-update-router.yml).

It starts the [Release Scan](platform-release-scan.md) in platform-lsp. The scan's own schedule remains the fallback for
a missed event.

## Trigger

`workflow_dispatch`, dispatched by the GitHub App webhook listener when a run succeeds:

| New version of | Run                                                                                  |
|----------------|--------------------------------------------------------------------------------------|
| a component    | the component's CI, on its default branch or on a release tag                        |
| an application | [Post-Update Flow](../post-update-flow.md), which publishes the application to FAR   |

The repositories and workflow files are listed in the `workflow_run` mappings of
[`github_events_config.json`](../../../gh-app-webhook-listener/terraform/environments/github_events_config.json). A manual
dispatch with the same inputs repeats a missed event.

## Inputs

| Input               | Required | Default | Description                                                        |
|---------------------|----------|---------|--------------------------------------------------------------------|
| `source_repository` | Yes      | -       | Repository the run belongs to, without the owner                   |
| `run_id`            | Yes      | -       | ID of the run                                                      |
| `source_title`      | No       | `''`    | Title of that run; shown in this run's title instead of the repository |
| `dry_run`           | No       | `false` | Report the matched platform branches without starting their update |

## Secrets and variables

| Name                      | Kind   | Purpose                                           |
|---------------------------|--------|---------------------------------------------------|
| `EUREKA_CI_APP_KEY`       | secret | GitHub App private key, starts the release scan   |
| `EUREKA_CI_APP_CLIENT_ID` | var    | GitHub App client ID                              |

## Permissions and tokens

The lookup job reads public data with `github.token` (`actions: read`, `contents: read`) and gets no secrets. The second
job uses a GitHub App token limited to platform-lsp with `permission-actions: write`.

## Configuration

The scan starts when, on at least one branch enabled in platform-lsp `.github/update-config.yml`,
`platform-descriptor.template.json` lists the name under `eureka-components` or `applications`. For a component, the
entry's `preRelease` value must also admit the build:

| Component build | `preRelease` values that match  |
|-----------------|---------------------------------|
| default branch  | `only`, `true`, not set         |
| release tag     | `false`, `true`, not set        |

## Design notes

- **One scan covers many events.** If a scan is already waiting to start, the router does not add another one: the
  waiting scan reads the versions when it runs.
- **The scan updates every enabled branch**, not only the matched ones. Waiting runs replace each other, so a scan
  limited to one branch could be lost.
- **Applications are routed when Post-Update Flow completes, not by their push event.** The push arrives before the
  version is in FAR. The application name is taken from the run title.
- **The listener mask is wide on purpose.** A repository the platform does not contain matches nothing here.

## Related

- [Release Scan](platform-release-scan.md)
- [Application Update Router](../application-update-router.md)
- [Post-Update Flow](../post-update-flow.md)
