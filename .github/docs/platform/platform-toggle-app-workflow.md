# Platform Toggle App Workflow

Enables or disables one workflow file across many application repositories in a single run, for example to pause
scheduled CI during maintenance and turn it back on afterwards. The target repositories come either from a
platform descriptor or from an explicit list. Workflow:
[platform-toggle-app-workflow.yml](../../workflows/platform-toggle-app-workflow.yml).

## Trigger

Manual `workflow_dispatch` only. Only the Kitfox team and org admins can run workflows in kitfox-github, so there is
no separate approval step.

## Inputs

| Input             | Type    | Required/Default | Description                                                              |
|-------------------|---------|------------------|--------------------------------------------------------------------------|
| `source_type`     | choice  | required         | `platform-descriptor` or `explicit-list`                                 |
| `platform_branch` | string  | conditional      | platform-lsp branch to read the descriptor from (`platform-descriptor`)  |
| `app_list`        | string  | conditional      | Comma-separated `app-*` repositories (`explicit-list`)                   |
| `workflow_name`   | string  | required         | Workflow file name to toggle, `<workflow>.yml`                           |
| `action`          | choice  | required         | `enable` or `disable`                                                    |
| `dry_run`         | boolean | `false`          | Only check that the workflow exists in each repository                   |

## Secrets and variables

| Name                      | Kind     | Used for                                     |
|---------------------------|----------|----------------------------------------------|
| `EUREKA_CI_APP_CLIENT_ID` | variable | GitHub App client ID for the per-app tokens  |
| `EUREKA_CI_APP_KEY`       | secret   | GitHub App private key                       |

## Permissions and tokens

- Workflow default: `contents: read`.
- `get-applications`: no App token. The platform descriptor is fetched anonymously from the public platform-lsp.
- `toggle-workflows` (matrix, one leg per app): App token with owner `folio-org`, repositories `<app>` (that one
  repository only) and `permission-actions: write`, used by `gh workflow enable|disable|view`.
- `summary`: no App token; it only reads the result artifacts of the matrix legs.

The Eureka CI GitHub App must be installed on the target repositories.

## Design notes

- Toggle only targets `app-*` repositories: the descriptor list is filtered to `app-*` names, and explicit entries
  must match `^app-[a-z0-9-]+$`. The workflow cannot be pointed at kitfox-github, platform-lsp or other repos.
- Inputs are validated by pattern: `platform_branch` by safe branch characters without `..`, `workflow_name` as a
  plain `*.yml` / `*.yaml` file name. All inputs reach scripts through `env`.
- The descriptor source takes both `applications.required` and `applications.optional`, so the whole platform is
  covered.
- Each matrix leg mints its own single-repository token, so a leg can never act on another repository.
- `fail-fast: false` and `max-parallel: 5`: one failing repository does not stop the rest, and the API load stays
  moderate. Only an unexpected `gh` error fails a leg; `not_found` and `already_set` are reported, not failed.
- Per-repository results travel as artifacts (`result-<app>`) because matrix job outputs cannot be collected
  reliably; the `summary` job aggregates them into the run summary.
- Workflows are identified by file name, not display name. A disabled workflow stays disabled until enabled again.

## Related

- [Platform CI Overview](README.md)
- [Snapshot Flow](snapshot-flow.md)
- [Release Flow](release-flow.md)
- [Platform Post-Release Bump](platform-post-release-bump.md)
