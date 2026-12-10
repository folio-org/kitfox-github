# Platform Snapshot Flow

The `snapshot` branch of platform-lsp tracks the newest pre-release builds of every application and Eureka component.
It runs through the same chain as the release branches: platform-lsp `release-scan.yml` on a schedule, then
[Release Update](platform-release-update.md) and [Release Update Flow](platform-release-update-flow.md). What makes it
different is only its entry in platform-lsp `.github/update-config.yml`. Real values:
[platform-lsp update-config.yml](https://github.com/folio-org/platform-lsp/blob/master/.github/update-config.yml);
schema: [Update Configuration Schema](../update-config.md).

## Template and versions

- Every template entry reads `{"name": "<app>", "version": "latest", "preRelease": "only"}`. `latest` means no
  version window: the newest build in the entry's channel wins, and resolution fails rather than keeping an old
  value. `latest` never reaches `platform-descriptor.json`.
- The channel is `preRelease` on each template entry. The branch key `pre_release` is only validated.
- A range still works for an entry that must be held back, but on this branch it has to anchor on a `-SNAPSHOT`
  stem: SemVer sorts `X.Y.Z-SNAPSHOT.N` below `X.Y.Z`.
- With `descriptor_build_offset` set, the platform version is `<stem>.<offset + run number>`.
- Applications on their own snapshot branches are updated by [Application Update](platform-application-update.md)
  and moved past a release by [Post-Release Bump](platform-post-release-bump.md).

## Two cadences

| Setting                    | Direct commit                                   | Deployment-gated                                  |
|----------------------------|-------------------------------------------------|---------------------------------------------------|
| `need_pr`                  | `false`                                         | `true`                                            |
| `ruleset.enabled`          | `false`                                         | `true`, with `ruleset.merge_queue.enabled: true`  |
| `deployment.enabled`       | `false`                                         | `true`                                            |
| Where updates land         | `snapshot`, every run with changes              | update branch, behind one PR                      |
| Gate before `snapshot`     | Inline FAR validation; a failure skips the run's commit | PR check, then merge group check and deployment |

## Deployment-gated cadence

```mermaid
flowchart LR
  scan[Scheduled update runs] --> pr[Update PR]
  pr -->|added to merge queue| mg[Merge group ref]
  mg --> mqc[Merge Queue Check: validate, compile, deploy]
  mqc -->|green| merged[Merged into snapshot]
  mqc -->|red or timeout| pr
```

1. Update runs accumulate commits on the update branch behind one PR; [Release PR Check](platform-release-pr-check.md)
   validates every push.
2. Something outside the scan (a scheduled job in Jenkins or a person) adds the PR to the merge queue.
3. GitHub builds `gh-readonly-queue/<base>/pr-<n>-<sha>`. The webhook listener runs
   [Merge Queue Check](platform-merge-queue-check.md), which validates the platform, compiles Stripes, then runs the
   Jenkins job `<folder>/<job>` with `<ref_parameter>=<merge group ref>` and polls it until `timeout_minutes`.
4. Green merges the PR and [Post-Merge Flow](platform-post-merge-flow.md) deletes the update branch; the next run with
   changes opens a new PR. Red or timed out ejects the PR: `snapshot` stays at the last deployed state and the PR
   keeps accumulating.

The deployment is skipped (the check still runs) when the merge group touches no platform file:
`platform-descriptor.json`, `package.json`, `yarn.lock` or `stripes.*.js`.

## Couplings that are easy to miss

- `need_pr` and `ruleset.enabled` change in one commit. `need_pr: true` without the ruleset opens a PR that nothing
  merges; the ruleset without `need_pr: true` blocks the direct commit, which pushes with platform-lsp `github.token`.
- `deployment.timeout_minutes` plus 10 minutes must stay below `ruleset.merge_queue.check_response_timeout_minutes`,
  otherwise Merge Queue Check rejects the merge group as misconfigured. Size the queue so one entry deploys at a time.
- Deployment needs `vars.JENKINS_URL`, `secrets.JENKINS_USER` and `secrets.JENKINS_API_TOKEN` in kitfox-github, plus
  `deployment.jenkins_job` and `deployment.ref_parameter`; missing values reject the merge group.
- While the PR is queued GitHub locks the update branch, and update runs in that window are skipped with a warning.
- Falling back to direct commits: set `need_pr` and `ruleset.enabled` to `false` in one commit, then close the open
  update PR and delete the update branch. A stale PR merged later would land over newer direct commits.

## Related

- [Release Flow](release-flow.md)
- [Platform CI index](README.md)
- [Branch Ruleset Automation](../branch-ruleset-automation.md)
