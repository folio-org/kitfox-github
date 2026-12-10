# Platform Release Flow

How a platform release branch (`<release-branch>`, pattern `R<N>-<YYYY>`) in platform-lsp is cut, kept up to date,
checked and merged. Each stage is one workflow; the branch entry in platform-lsp `.github/update-config.yml` decides
which path the stages take. Real values: [platform-lsp update-config.yml](https://github.com/folio-org/platform-lsp/blob/master/.github/update-config.yml);
schema: [Update Configuration Schema](../update-config.md).

## Stages

1. **Prepare.** [Release Preparation](platform-release-preparation.md) (manual) cuts the `app-*` release branches,
   creates `<release-branch>` in platform-lsp with only `platform-descriptor.template.json`, and adds the branch entry
   to the update config on the default branch. That config commit makes the webhook listener run
   [Branch Ruleset Automation](../branch-ruleset-automation.md), which creates or removes the branch ruleset.
2. **Fill placeholders.** The new template holds `^VERSION_<x>` placeholders for `eureka-components`. Until a person
   replaces them with real constraints, every update run skips the branch with a warning and stays green.
3. **Update applications.** [Application Update](platform-application-update.md) (manual) updates the `app-*`
   branches through the application update flow; new application versions reach FAR through the
   [post-update flow](../post-update-flow.md).
4. **Update the platform.** platform-lsp `release-scan.yml` runs on a schedule, reads the config, and calls
   [Release Update](platform-release-update.md) for each enabled branch, which runs
   [Release Update Flow](platform-release-update-flow.md): resolve the template against FAR and Docker Hub, refresh
   UI dependencies and `yarn.lock`, bump the platform version, then deliver the result (see below).
5. **Check.** [Release PR Check](platform-release-pr-check.md) validates the update PR against FAR and compiles
   Stripes, publishing the required check `eureka-ci/release-platform-validation`.
6. **Merge.** With a merge queue, [Merge Queue Check](platform-merge-queue-check.md) publishes the same check on the
   merge group, optionally after a deployment. [Post-Merge Flow](platform-post-merge-flow.md) then deletes the
   merged update branch.
7. **Release.** Creating a GitHub release runs `release-package.yml` in platform-lsp, which builds the artifacts.
   [Post-Release Bump](platform-post-release-bump.md) (manual) moves the applications' snapshot versions past the
   release.

## Delivery: direct commit or update PR

| `need_pr` | Where the update lands                                     | Validation before it lands                 |
|-----------|------------------------------------------------------------|--------------------------------------------|
| `false`   | Committed straight to `<release-branch>`                   | Inline FAR validation in the update flow   |
|           |                                                            | (unless `skip_interface_validation`)       |
| `true`    | Committed to `<update-prefix>/<release-branch>`, one PR    | Release PR Check, then Merge Queue Check   |

With `need_pr: true` there is a single long-lived PR per branch: later runs add commits and rewrite its title and
body. The update branch name comes from `update_config.update_branch_format`.

## Branch keys that shape the flow

| Key                            | Effect                                                                        |
|--------------------------------|-------------------------------------------------------------------------------|
| `enabled`                      | Branch is scanned at all                                                      |
| `need_pr`                      | Direct commit vs update PR (table above)                                      |
| `pre_release`                  | Validated only; the FAR channel comes from `preRelease` on each template entry |
| `descriptor_build_offset`      | Set: version is `<stem>.<offset + run number>`; empty: build segment +1       |
| `yarn_lock_update`             | `always`, `on_package_change` or `never`                                      |
| `ruleset.enabled`              | Branch ruleset with the required check (and merge queue, if enabled)          |
| `ruleset.merge_queue.*`        | Queue sizing and `check_response_timeout_minutes`                             |
| `deployment.*`                 | Merge group deployment through `<folder>/<job>` in Jenkins (see Snapshot Flow) |

## Couplings that are easy to miss

- `need_pr` and `ruleset.enabled` change together. Release PR Check and Merge Queue Check post nothing (or reject)
  for a branch with `need_pr: false`, so a ruleset on it blocks every PR; and the direct commit of a `need_pr: false`
  branch pushes with platform-lsp `github.token`, which the ruleset blocks unless that identity can bypass it.
- While the update PR sits in the merge queue, GitHub locks the update branch. Update runs in that window are skipped
  with a warning; the next run after the queue entry clears picks up the changes.
- Post-Merge Flow deletes the update branch only if it still points at the merged head; a branch that moved on is kept.
- An update PR missing the configured `labels` gets no check run, so the required check never reports.
- The platform `version` in the template must keep its trailing build segment; version calculation needs it.

## Related

- [Snapshot Flow](snapshot-flow.md)
- [Platform CI index](README.md)
