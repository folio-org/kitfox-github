# Branch Ruleset Automation

Keeps the branch rulesets of an application or platform repository in line with its `.github/update-config.yml`.
An orchestrator, [branch-ruleset-automation.yml](../workflows/branch-ruleset-automation.yml), builds one matrix entry
per branch and calls [branch-ruleset-automation-flow.yml](../workflows/branch-ruleset-automation-flow.yml), which
creates, updates or disables the ruleset of that branch and notifies Slack. Everything repository-specific comes from
the target repository's configuration.

## Trigger

- The GitHub App webhook listener dispatches the orchestrator on a `push` to `<default-branch>` of an `<app>`
  repository or the platform repository that touches `.github/update-config.yml`. The mapping lives in the
  listener's events configuration; see [listener README](../../gh-app-webhook-listener/README.md). A push with an
  empty commit list (for example a branch creation) lists no files and does not dispatch.
- Manual `workflow_dispatch` in kitfox-github with `repo_owner` and `repo_name`.
- The flow is `workflow_call` only; the orchestrator is its sole caller.

## Inputs

Orchestrator (`workflow_dispatch`):

| Input        | Type   | Default  | Description                                       |
|--------------|--------|----------|---------------------------------------------------|
| `repo_owner` | string | required | Owner of the target repository                    |
| `repo_name`  | string | required | Target repository name                            |
| `head_sha`   | string | `''`     | Commit that changed the configuration (for links) |

Flow (`workflow_call`), filled from the matrix; it also takes `repo_owner`, `repo_name` and `head_sha` as above:

| Input             | Type   | Default            | Description                                         |
|-------------------|--------|--------------------|-----------------------------------------------------|
| `branch`          | string | required           | Branch the ruleset applies to                       |
| `ruleset_pattern` | string | `"{0}-eureka-ci"`  | Ruleset name pattern, `{0}` is the branch           |
| `required_checks` | string | `"[]"`             | JSON array of required status checks                |
| `merge_queue`     | string | `"{}"`             | JSON object with merge queue settings               |
| `bypass_actors`   | string | `"[]"`             | JSON array of bypass actors                         |
| `enforcement`     | string | `"active"`         | `active` or `disabled`                              |

Flow outputs: `outcome` (`created`, `updated`, `disabled`, `skipped`, `failed`), `ruleset_id`, `message`.

## Secrets and variables

| Name                          | Kind   | Where it is read                     | Purpose                                         |
|-------------------------------|--------|--------------------------------------|-------------------------------------------------|
| `EUREKA_CI_APP_KEY`           | secret | kitfox-github                        | GitHub App private key                          |
| `EUREKA_CI_SLACK_BOT_TOKEN`   | secret | kitfox-github                        | Slack bot token                                 |
| `EUREKA_CI_APP_CLIENT_ID`     | var    | kitfox-github                        | GitHub App client id                            |
| `EUREKA_CI_APP_ID`            | var    | kitfox-github                        | Default for `null` integration and actor ids    |
| `GENERAL_SLACK_NOTIF_CHANNEL` | var    | kitfox-github                        | General channel; skipped when empty             |
| `SLACK_NOTIF_CHANNEL`         | var    | target repository, through the API   | Team channel; skipped when missing              |

The orchestrator reads both secrets from kitfox-github and passes them to the flow explicitly; the flow declares them
under `on.workflow_call.secrets`.

## Permissions and tokens

Workflow permissions: `contents: read`; nothing is written with `github.token`. Every call to the target repository
(reading the configuration, listing and writing rulesets, reading `SLACK_NOTIF_CHANNEL`) uses a GitHub App token
minted with `vars.EUREKA_CI_APP_CLIENT_ID` and `secrets.EUREKA_CI_APP_KEY`, scoped to the target repository. No
`permission-*` input is set, so the token carries the App installation's permissions, which must include repository
administration. The workflow makes no commits.

## Configuration

The ruleset of each branch is the global `update_config.ruleset` block merged with the branch's own `ruleset`
block, on top of built-in defaults (full schema: [Update Configuration Schema](update-config.md)):

```yaml
update_config:
  enabled: true
  ruleset:
    enabled: <true|false>
    pattern: "<prefix>{0}<suffix>"
    required_checks:
      - context: "<check-context>"
    bypass_actors:
      - actor_type: "Integration"
        bypass_mode: "always"
branches:
  - <branch>:
      enabled: true
      ruleset:
        enabled: <true|false>
```

Merge rules:

- Precedence is defaults, then global `update_config.ruleset`, then the branch `ruleset`.
- Objects merge key by key at every depth: a branch can change one `merge_queue` key and inherit the rest.
- Arrays and scalars replace. A branch `required_checks` or `bypass_actors` discards the inherited list, so restate
  every entry it still needs; omit the key to inherit.
- The built-in default has `ruleset.enabled: false`; a ruleset becomes active only when the merged `enabled` is
  `true`.
- `integration_id` in a required check and `actor_id` in a bypass actor may be `null` or omitted; they resolve to
  `vars.EUREKA_CI_APP_ID`.
- The global `pattern` defines ownership (see below); a branch-level `pattern` only names that branch's ruleset.

## Enforcement behavior

For a branch with `enabled: true` that exists in the repository:

| Merged `ruleset.enabled` | Ruleset exists | Result                         |
|--------------------------|----------------|--------------------------------|
| `true`                   | no             | Created, active                |
| `true`                   | yes            | Updated, active                |
| not `true`               | no             | Skipped                        |
| not `true`               | yes            | Enforcement set to `disabled`  |

Rulesets of dropped branches: a ruleset is owned by the automation when its name matches the global `pattern`
(the part in place of `{0}` is the branch). An owned, non-disabled ruleset is disabled when its branch is not an
`enabled: true` entry: the branch has `enabled: false`, was removed from `branches`, `update_config.enabled` is not
`true`, or the file is missing (then the default pattern applies).

- Rulesets are never deleted; enabling the branch again reactivates its ruleset on the next run.
- An enabled branch that does not exist yet keeps whatever ruleset it has.
- Rulesets that do not match the pattern, and already disabled ones, are not touched.
- A global `pattern` without `{0}` disables nothing; the run logs a warning.

## Design notes

- A `need_pr: false` branch takes direct pushes, which a merge queue rule rejects unless the pusher is a bypass
  actor. Keep `ruleset.enabled` and `need_pr` in step and change both in one commit.
- A required check must be published by the App named in its `integration_id`; a check run created with
  `github.token` belongs to GitHub Actions and never satisfies the rule.
- A failed ruleset listing fails the prepare job instead of silently skipping the dropped-branch check, so the run
  can be retried. The matrix runs with `fail-fast: false`, and the flow is serialized per repository and branch.

## Related

- [Update Configuration Schema](update-config.md)
- [Merge Queue Check](merge-queue-check.md)
- [Branch Ruleset Management action](../actions/branch-ruleset-management/README.md)
- [Get Update Config action](../actions/get-update-config/README.md)
