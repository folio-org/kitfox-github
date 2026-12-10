# Platform Merge Queue Check

Validates a platform-lsp merge group and reports the result as a check run on the merge group commit, so the
merge queue merges only a platform that passes validation, compiles the Stripes UI and, where a branch configures
it, deploys. Workflow: [platform-merge-queue-check.yml](../../workflows/platform-merge-queue-check.yml).

## Trigger

The webhook listener dispatches it on `merge_group` `checks_requested` events from platform-lsp; manual
`workflow_dispatch` also works. Only the Kitfox team and org admins can run workflows in kitfox-github, so there is
no separate approval step.

## Inputs

| Input         | Type   | Required/Default | Description                                                                  |
|---------------|--------|------------------|------------------------------------------------------------------------------|
| `repo_owner`  | string | required         | Owner of the repository that owns the merge group                            |
| `repo_name`   | string | required         | Repository that owns the merge group                                         |
| `head_sha`    | string | required         | Head commit of the merge group (full SHA)                                    |
| `base_branch` | string | required         | Target branch of the merge group                                             |
| `head_branch` | string | `''`             | Merge group ref `gh-readonly-queue/<release-branch>/pr-<n>-<base-sha>`        |

## Secrets and variables

| Name                          | Kind     | Used for                                                     |
|-------------------------------|----------|--------------------------------------------------------------|
| `EUREKA_CI_APP_CLIENT_ID`     | variable | GitHub App client ID for the per-job tokens                  |
| `EUREKA_CI_APP_KEY`           | secret   | GitHub App private key                                       |
| `FAR_URL`                     | variable | FAR API used by platform validation                          |
| `JENKINS_URL`                 | variable | Jenkins base URL (only for branches with a deployment)       |
| `JENKINS_USER`                | secret   | Jenkins user of the API token (deployment only)              |
| `JENKINS_API_TOKEN`           | secret   | Jenkins API token (deployment only)                          |
| `EUREKA_CI_SLACK_BOT_TOKEN`   | secret   | Slack notifications                                          |
| `GENERAL_SLACK_NOTIF_CHANNEL` | variable | General Slack channel (optional)                             |

The team channel comes from the platform-lsp repository variable `SLACK_NOTIF_CHANNEL`, read through the App token.

## Permissions and tokens

The workflow default is `contents: read`. Every App token uses owner `folio-org` and repositories `platform-lsp`:

| Job                                                                     | App token permission      | Used for                              |
|-------------------------------------------------------------------------|---------------------------|---------------------------------------|
| `create-check-run`, `validate-platform`, `deploy`, `finalize-check-run` | `checks: write`           | Create and update the check run       |
| `pre-check`                                                             | `contents: read`          | Read `update-config.yml`, compare API |
| `notify`                                                                | `actions-variables: read` | Read the team Slack channel variable  |
| `build-stripes`                                                         | none                      | Job runs with `permissions: {}`       |

Checkouts of platform-lsp use the job's `github.token` with `persist-credentials: false`. Jenkins is reached with
`JENKINS_USER` / `JENKINS_API_TOKEN` through [trigger-jenkins-job](../../actions/trigger-jenkins-job/README.md).

## Configuration

Read from platform-lsp `master`, never from the merge group itself.
```yaml
update_config:
  enabled: true
branches:
  - <release-branch>:
      enabled: true
      need_pr: true
      deployment:
        enabled: true
        jenkins_job: "<folder>/<job>"
        ref_parameter: "<PARAMETER_NAME>"
        timeout_minutes: <minutes>
        poll_interval_seconds: <seconds>
      ruleset:
        merge_queue:
          check_response_timeout_minutes: <minutes>
```

Real values: [platform-lsp update-config.yml](https://github.com/folio-org/platform-lsp/blob/master/.github/update-config.yml);
schema: [Update Configuration Schema](../update-config.md#deployment-configuration).

## Design notes

- The check run `eureka-ci/release-platform-validation` is the same context the PR check reports and is required
  by the platform-lsp rulesets. The Checks API accepts only App tokens, so every check update goes through the App.
- The check run is created before the configuration is read and always ends `success`, `failure` or `cancelled`,
  never `neutral`/`skipped` (GitHub counts those as passing). Unconfigured or misconfigured branches are rejected.
- `build-stripes` installs the merge group's untrusted `package.json` / `yarn.lock` with `permissions: {}`, no
  secrets, no App token and `yarn install --ignore-scripts`.
- Only a merge group that changes a platform file (descriptor, `package.json`, `yarn.lock`, `stripes.*.js`) is
  deployed; the others are validated and built only. Changed files come from comparing `<base-sha>` with `head_sha`.
- The deployment passes the immutable merge group ref in `<PARAMETER_NAME>`. Timeouts are layered:
  `timeout_minutes` (Jenkins wait) + 10 must stay below `check_response_timeout_minutes`, so the check reports
  before the queue gives up. `pre-check` rejects a configuration that breaks this.
- The Jenkins user needs only Overall/Read plus Job/Read, Job/Build and Job/Cancel on the deployment job; Cancel
  stops the build or queue item on timeout or run cancellation. Dequeuing a merge group does not stop a running
  deployment: cancel this run, then stop the Jenkins build if it is still running.
- Inputs are validated by pattern (repository fixed to platform-lsp, full SHA, safe branch characters) and reach
  scripts through `env`.

## Related

- [Platform Release PR Check](platform-release-pr-check.md)
- [Platform Post-Merge Flow](platform-post-merge-flow.md)
- [Branch Ruleset Automation](../branch-ruleset-automation.md)
- [Platform CI Overview](README.md)
