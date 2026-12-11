# Release Application Version Flow

Creates a GitHub Release for an application version: it reads the version from `application.lock.json` at the given
commit, tags it `v<version>`, attaches the descriptor and notifies Slack. Source:
[`release-application-version-flow.yml`](../workflows/release-application-version-flow.yml).

It does not publish to FAR or announce the release in the release channel. [Post-Update Flow](post-update-flow.md) does
that, including for a release created by hand, with its `force` input.

Outputs: `release_created` (`true` / `skipped` / `dry_run` / `false`), `release_url`, `tag_name`, `app_version`,
`failure_reason`.

## Trigger

`workflow_call` from two callers:

- The application repository's manual release workflow (`app-<name>`, from the app template), with `use_github_app`
  left `false`. It passes only `EUREKA_CI_SLACK_BOT_TOKEN`.
- [Post-Update Flow](post-update-flow.md) in kitfox-github after a successful FAR publish of a non-SNAPSHOT version,
  with `use_github_app: true`. It passes `EUREKA_CI_APP_KEY` and `EUREKA_CI_SLACK_BOT_TOKEN`.

Runs for the same repository are serialized and never cancelled.

## Inputs

| Input            | Required | Default | Description                                                               |
|------------------|----------|---------|---------------------------------------------------------------------------|
| `repo_owner`     | Yes      | -       | Repository owner (`<org>`)                                                |
| `repo_name`      | Yes      | -       | Repository name (`app-<name>`)                                            |
| `commit_sha`     | No       | `''`    | Commit to tag; empty means the head of `base_branch`                      |
| `base_branch`    | No       | `''`    | Branch to check out when no commit is given; shown in the notification    |
| `release_notes`  | No       | `''`    | Release body; defaults to `Release v<version>`                            |
| `dry_run`        | No       | `false` | Resolve everything, create nothing, send no Slack message                 |
| `use_github_app` | No       | `false` | Use the GitHub App token; only when the target repository differs from the caller |

## Secrets and variables

Secrets are declared under `on.workflow_call.secrets`, all optional; callers must pass them explicitly.

| Name                          | Kind   | Purpose                                                              |
|-------------------------------|--------|----------------------------------------------------------------------|
| `EUREKA_CI_SLACK_BOT_TOKEN`   | secret | Slack notifications                                                  |
| `EUREKA_CI_APP_KEY`           | secret | GitHub App private key; needed only with `use_github_app`            |
| `EUREKA_CI_APP_CLIENT_ID`     | var    | GitHub App client ID; needed only with `use_github_app`              |
| `SLACK_NOTIF_CHANNEL`         | var    | Team channel of the target repository; optional                      |
| `GENERAL_SLACK_NOTIF_CHANNEL` | var    | Shared channel; optional                                             |

## Permissions and tokens

The workflow requests `contents: write`; the calling job must grant it. Without `use_github_app` the tag and release
are created with `github.token`, and `SLACK_NOTIF_CHANNEL` resolves directly from the calling repository.

With `use_github_app`, each job creates a GitHub App token from `vars.EUREKA_CI_APP_CLIENT_ID` and
`secrets.EUREKA_CI_APP_KEY`, limited to the target repository: `permission-contents: write` to create the release, and
`permission-actions-variables: read` to read the target repository's `SLACK_NOTIF_CHANNEL` through the API. Releases
created with `github.token` show `github-actions[bot]` as author.

## Design notes

- Re-runs are safe: an existing release for the tag is reported as `skipped` with its URL.
- SNAPSHOT versions and a missing or version-less `application.lock.json` are refused. These are reported through
  `failure_reason` and `release_created: false` rather than a failed job, so the notification still goes out.
- The release asset `application-descriptor.json` is a copy of `application.lock.json` at the tagged commit.
- Checkout does not persist credentials; only `gh` calls carry the token.

## Related

- [Post-Update Flow](post-update-flow.md)
- [Application Update Flow](application-update-flow.md)
- [Publish App Descriptor](../actions/publish-app-descriptor/README.md)
