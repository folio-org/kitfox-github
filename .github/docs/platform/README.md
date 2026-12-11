# Platform CI

CI for the platform repository [folio-org/platform-lsp](https://github.com/folio-org/platform-lsp) lives in
kitfox-github as `.github/workflows/platform-*.yml`, with composite actions under
[`.github/actions/platform/`](../../actions/platform/). platform-lsp keeps two workflows of its own:
`release-scan.yml`, a branch matrix built from its update configuration that calls `platform-release-update.yml`, and
`release-package.yml`, which builds the release artifacts. All behavior per branch comes from platform-lsp
`.github/update-config.yml` ([schema](../update-config.md)).

| Workflow doc                                                | Trigger                                    | Runs in       | Token                                               |
|-------------------------------------------------------------|--------------------------------------------|---------------|-----------------------------------------------------|
| [Release Scan](platform-release-scan.md)                    | Schedule and manual dispatch in platform-lsp, Update Router | platform-lsp  | platform-lsp `github.token`          |
| [Update Router](platform-update-router.md)                  | Webhook listener dispatch (component build, application published) | kitfox-github | App token scoped to platform-lsp |
| [Release Update](platform-release-update.md)                | `workflow_call` from Release Scan          | platform-lsp  | platform-lsp `github.token`                         |
| [Release Update Flow](platform-release-update-flow.md)      | `workflow_call` from Release Update        | platform-lsp  | platform-lsp `github.token`                         |
| [Release PR Check](platform-release-pr-check.md)            | Webhook listener dispatch (PR, check suite) | kitfox-github | App token scoped to platform-lsp                    |
| [Merge Queue Check](platform-merge-queue-check.md)          | Webhook listener dispatch (merge group)    | kitfox-github | App token scoped to platform-lsp                    |
| [Post-Merge Flow](platform-post-merge-flow.md)              | Webhook listener dispatch (PR closed)      | kitfox-github | App token scoped to platform-lsp                    |
| [Release Preparation](platform-release-preparation.md)      | Manual `workflow_dispatch`                 | kitfox-github | App key passed to the called flows                  |
| [Application Update](platform-application-update.md)        | Manual `workflow_dispatch`                 | kitfox-github | App key passed to the called flows                  |
| [Post-Release Bump](platform-post-release-bump.md)          | Manual `workflow_dispatch`                 | kitfox-github | App key passed to the called flows                  |
| [Toggle App Workflow](platform-toggle-app-workflow.md)      | Manual `workflow_dispatch`                 | kitfox-github | App token per `app-*` repository                    |

Only Kitfox and org admins can run workflows in kitfox-github, so the manual workflows have no separate approval
step. Workflows that run in platform-lsp commit as `eureka-ci[bot]` but open pull requests as
`github-actions[bot]`; workflows in kitfox-github act as the Eureka CI GitHub App
(`vars.EUREKA_CI_APP_CLIENT_ID` + `secrets.EUREKA_CI_APP_KEY`).

## Process overviews

- [Release Flow](release-flow.md): how a release branch is prepared, updated, checked and merged.
- [Snapshot Flow](snapshot-flow.md): the snapshot branch on the same chain, with a deployment-gated merge queue.
- [Update Configuration Schema](../update-config.md): every key the platform workflows read.

## Related

- [kitfox-github CI Overview](../../CI.md)
- [Branch Ruleset Automation](../branch-ruleset-automation.md)
