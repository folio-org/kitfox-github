# Platform Release Preparation

Cuts a new platform release branch from the previous one. It prepares the release branch of every application the
previous platform release lists (plus any new ones) through the shared
[release preparation flow](../release-preparation-flow.md), then creates the platform-lsp release branch with a
descriptor template pinned to the prepared application versions and registers the branch in the platform update
configuration.

Workflow: [platform-release-preparation.yml](../../workflows/platform-release-preparation.yml)

## Trigger

Manual `workflow_dispatch` in kitfox-github. Only Kitfox and org admins can run workflows there, so there is no
separate approval step. One run per new release branch at a time.

## Inputs

| Input                     | Required | Default    | Description                                                         |
|---------------------------|----------|------------|---------------------------------------------------------------------|
| `previous_release_branch` | yes      |            | Existing release branch to cut from, `R<N>-<YYYY>` pattern          |
| `new_release_branch`      | yes      |            | Release branch to create, same pattern, must not exist yet          |
| `new_applications`        | no       | empty      | Extra `app-*` names, separated by commas, spaces or newlines        |
| `use_snapshot_fallback`   | no       | `false`    | Cut an app from its snapshot branch when it has no previous release |
| `use_snapshot_version`    | no       | `false`    | Take the app's snapshot version as the base version                 |
| `branch_name`             | no       | empty      | Display name written to the new branch entry in the update config   |
| `branch_description`      | no       | generic    | Description written to the new branch entry                         |
| `need_pr`                 | no       | `true`     | Deliver updates of the new branch through an update PR              |
| `prerelease_mode`         | no       | `false`    | `false`, `true` or `only`, written to the new branch entry          |
| `dry_run`                 | no       | `false`    | Run the check phase only; create and commit nothing                 |

## Secrets and variables

All live in kitfox-github.

| Name                          | Kind     | Used for                                                              |
|-------------------------------|----------|-----------------------------------------------------------------------|
| `EUREKA_CI_APP_KEY`           | secret   | GitHub App private key                                                |
| `EUREKA_CI_APP_CLIENT_ID`     | variable | GitHub App client ID, read by the called flows                        |
| `EUREKA_CI_SLACK_BOT_TOKEN`   | secret   | Platform-level Slack notification                                     |
| `GENERAL_SLACK_NOTIF_CHANNEL` | variable | Channel for that notification                                         |

`EUREKA_CI_APP_KEY` is passed explicitly to [release-preparation-flow](../release-preparation-flow.md) and
[commit-and-push-changes](../commit-and-push-changes.md); there is no `secrets: inherit` at this level.

## Permissions and tokens

- Workflow default is `contents: read`; the jobs that call the flows grant `contents: write`.
- platform-lsp is checked out read-only with `github.token` (`persist-credentials: false`).
- Both platform-lsp commits go through commit-and-push-changes with `use_github_app: true`; the token comes from
  `vars.EUREKA_CI_APP_CLIENT_ID` and `secrets.EUREKA_CI_APP_KEY`, scoped to the org owner, platform-lsp only, and
  `permission-contents: write`. The application flows mint the same kind of token per `app-*` repository.
- Commits are authored by `eureka-ci[bot]`.

## Configuration

Adds one entry to `.github/update-config.yml` on the platform-lsp default branch:

```yaml
branches:
  - <release-branch>:
      enabled: true
      name: "<branch_name>"
      description: "<branch_description>"
      need_pr: <need_pr>
      pre_release: "<prerelease_mode>"
      yarn_lock_update: "on_package_change"
      ruleset:
        enabled: <need_pr>
```

When the file is missing it is seeded from `.github/templates/update-config.yml.template` on platform-lsp `master`.
Real values: [platform-lsp update-config.yml](https://github.com/folio-org/platform-lsp/blob/master/.github/update-config.yml);
schema: [Update Configuration Schema](../update-config.md).

## Design notes

- Both branch names must match `R<N>-<YYYY>` (optional `-<suffix>` parts) and differ; the previous branch must exist
  and the new one must not, so a typo cannot overwrite a live branch. New application names must match `app-*`.
- Two phases: every application is first prepared with `dry_run: true`; the real run starts only if all checks pass.
- The platform branch carries only `platform-descriptor.template.json`: application versions become `^<version>`,
  `eureka-components` become `^VERSION_<previous>` placeholders, and the platform version becomes
  `<release-branch>.0`. `platform-descriptor.json` and `.github` are removed from the new branch; the first
  successful update run creates the descriptor.
- The release update skips the branch while placeholders remain, so a human sets the component constraints first.
- `ruleset.enabled` follows `need_pr`; the config commit on the default branch also triggers
  [branch ruleset automation](../branch-ruleset-automation.md) through the webhook listener.

## Related

- [Release Flow](release-flow.md)
- [Release Preparation Flow](../release-preparation-flow.md), [Commit and Push Changes](../commit-and-push-changes.md)
- [Post-Release Bump](platform-post-release-bump.md)
