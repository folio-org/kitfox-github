# Post-Update Flow

Runs after an application update lands on a branch: it publishes the committed descriptor to FAR, deletes the merged
update branch, creates the GitHub Release and notifies Slack. Source:
[`post-update-flow.yml`](../workflows/post-update-flow.yml).

It runs in kitfox-github, never in application repositories: the FAR write credential and the GitHub App key exist
only here, so [Application Update Flow](application-update-flow.md) only commits and this workflow publishes.

## Trigger

`workflow_dispatch`, dispatched by the GitHub App webhook listener for `app-<name>` repositories:

| Mode | Listener event                                         | `pr_number` | Branches handled  | Jobs                                   |
|------|--------------------------------------------------------|-------------|-------------------|----------------------------------------|
| PR   | `pull_request` `closed`                                | set         | `need_pr: true`   | publish, delete update branch, release |
| push | `push` that changes `application.lock.json`            | empty       | `need_pr: false`  | publish, release                       |

A manual dispatch with the same inputs re-runs a missed or failed event.

**Manual release.** A manual dispatch with `force` publishes, releases and announces the latest commit of any branch,
for a release cut outside the branches listed in `update-config.yml`. The listener never sets `force`. Nothing checks
the descriptor's module compatibility in this mode, because the check normally runs in the update PR.

Runs for the same repository and branch are
serialized and never cancelled.

## Inputs

| Input        | Required | Default   | Description                                                   |
|--------------|----------|-----------|---------------------------------------------------------------|
| `repo_owner` | Yes      | the application organization | Repository owner; no other is accepted     |
| `repo_name`  | Yes      | -         | Repository name; must match `app-<name>`                      |
| `branch`     | Yes      | -         | Branch the update landed on: the PR base or the pushed branch |
| `head_sha`   | Without `force` | `''` | Full SHA: PR head commit (PR mode) or pushed commit (push mode); with `force`, empty means the latest commit of `branch` |
| `pr_number`  | No       | `''`      | PR number; empty selects push mode                            |
| `merged`     | No       | `'false'` | Whether the PR was merged; PR mode only                       |
| `force`      | No       | `false`   | Manual release of any branch; cannot be combined with `pr_number` |

## Secrets and variables

As a dispatched workflow it reads kitfox-github's own secrets. It passes `EUREKA_CI_APP_KEY` and
`EUREKA_CI_SLACK_BOT_TOKEN` explicitly to [Release Application Version Flow](release-application-version-flow.md).

| Name                          | Kind   | Purpose                                                             |
|-------------------------------|--------|---------------------------------------------------------------------|
| `FAR_WRITE_TOKEN`             | secret | Value of the FAR write header; publish job only                     |
| `EUREKA_CI_APP_KEY`           | secret | GitHub App private key: branch cleanup, channel lookup, release     |
| `EUREKA_CI_SLACK_BOT_TOKEN`   | secret | Slack notifications                                                 |
| `EUREKA_CI_APP_CLIENT_ID`     | var    | GitHub App client ID                                                |
| `FAR_URL`                     | var    | FAR base URL                                                        |
| `GENERAL_SLACK_NOTIF_CHANNEL` | var    | Shared channel; optional                                            |
| `APP_RELEASE_SLACK_CHANNEL`   | var    | Release announcement channel; optional                              |
| `SLACK_NOTIF_CHANNEL`         | var    | Team channel, read from the target repository through the API; optional |

## Permissions and tokens

The workflow requests `contents: read`; the release job raises it to `contents: write` for the called workflow. The
target repository always differs from kitfox-github, so every write uses a GitHub App token created from
`vars.EUREKA_CI_APP_CLIENT_ID` and `secrets.EUREKA_CI_APP_KEY`, limited to the target repository:
`permission-contents: write` for branch deletion, `permission-actions-variables: read` for the channel lookup, and
`use_github_app: true` for the release. The pre-check reads only public data with `github.token`. The publish job
checks out without credentials and gets no App token, so the FAR credential never shares a job with GitHub write access.

## Configuration

Reads `.github/update-config.yml` of the target repository from the ref hard-coded in the workflow, not from `<branch>`:

```yaml
update_config:
  enabled: true
  update_branch_format: <prefix>/{0}
branches:
  - <branch>:
      enabled: true
      need_pr: <true|false>
      publish: true   # false skips publish and, with it, the release
      release: true   # false publishes without a GitHub Release
```

See [Update Configuration Schema](update-config.md).

## Design notes

- PR mode processes only merged PRs whose head is the configured update branch; push mode skips `need_pr` branches,
  whose merged PR run handles them. Skips are reported, not failed.
- The descriptor must belong to the repository (`name` equals the repository, `id` is `<name>-<version>`), so one
  repository cannot publish another application's descriptor.
- An id already present in FAR counts as published, which makes re-runs safe; an unexpected FAR status fails the job.
- A release needs a successful publish (now or earlier) of a non-SNAPSHOT version. Release notes list the module diff
  between the compared commits and are empty when `application.lock.json` is new.
- Branch cleanup runs whatever the publish outcome; a branch that is already gone counts as deleted.
- With `force`, release notes are not built, and the release is announced even if it already exists on GitHub, so a
  release created by hand can be announced later. Every such run sends the announcement again.
- Slack: PR mode and `force` notify for every processed run; push mode only on publish failure or a new release. A failed
  pre-check always notifies, because nothing was published or released and the run must be re-triggered.

## Related

- [Application Update Flow](application-update-flow.md)
- [Release Application Version Flow](release-application-version-flow.md)
- [Update Configuration Schema](update-config.md)
- [Publish App Descriptor](../actions/publish-app-descriptor/README.md)
- [Get Update Config](../actions/get-update-config/README.md)
