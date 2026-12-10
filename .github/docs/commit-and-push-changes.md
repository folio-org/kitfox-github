# Commit and Push Changes

Reusable commit step: it checks out a target repository, overlays files from a workflow artifact, removes listed files,
commits everything that changed and pushes it to one branch. Source:
[`commit-and-push-changes.yml`](../workflows/commit-and-push-changes.yml).

Outputs: `commit_sha`, `branch_created`, `changes_made`, `failure_reason`, `merge_queue_locked`.

## Trigger

`workflow_call` only, from other kitfox-github workflows that prepare files in an earlier job of the same run:
application update, release preparation, post-release bump, dependency refresh and the platform release workflows.

## Inputs

| Input                      | Required | Default  | Description                                                              |
|----------------------------|----------|----------|--------------------------------------------------------------------------|
| `repo`                     | Yes      | -        | Target repository, `<org>/<repo>`                                        |
| `branch`                   | No       | `'main'` | Branch to commit to and push                                             |
| `commit_message`           | Yes      | -        | Commit message; multiline allowed                                        |
| `artifact_name`            | Yes      | -        | Artifact whose contents are unpacked over the repository root           |
| `dry_run`                  | No       | `false`  | Commit locally, do not push                                              |
| `use_github_app`           | No       | `false`  | Use the GitHub App token; only when the target repository differs from the caller |
| `source_branch`            | No       | `''`     | Check out this branch first and create `branch` from it when missing     |
| `deleted_files`            | No       | `''`     | Files or directories to remove before the commit, one per line           |
| `skip_on_merge_queue_lock` | No       | `false`  | Finish without failing when the push is rejected by a merge queue lock   |

## Secrets and variables

The secret is declared under `on.workflow_call.secrets` and is optional; callers that set `use_github_app` must pass
it explicitly.

| Name                      | Kind   | Purpose                                                  |
|---------------------------|--------|----------------------------------------------------------|
| `EUREKA_CI_APP_KEY`       | secret | GitHub App private key; needed only with `use_github_app` |
| `EUREKA_CI_APP_CLIENT_ID` | var    | GitHub App client ID; needed only with `use_github_app`   |

## Permissions and tokens

The workflow requests `contents: write`. With `use_github_app`, a GitHub App token is created from
`vars.EUREKA_CI_APP_CLIENT_ID` and `secrets.EUREKA_CI_APP_KEY`, limited to the target repository with
`permission-contents: write`; it is used for checkout and push. Otherwise `github.token` is used, which can only push
to the repository the run belongs to.

The git identity is always `eureka-ci[bot]`, whichever token pushes, so the commits pass the organization CLA check.

## Design notes

- The artifact must be uploaded by an earlier job of the same run; its paths are relative to the repository root.
- Nothing to commit is a failure (`changes_made: false`, `failure_reason` set), so callers gate the call on their
  own change detection.
- Missing entries in `deleted_files` are skipped, not reported as errors.
- With `source_branch`, the commit lands on `branch`; `branch_created` tells whether it was new. Without it, `branch`
  is checked out directly and must exist.
- The push is a plain fast-forward push. A rejected push fails the run, except a merge queue lock when
  `skip_on_merge_queue_lock` is set: then the run succeeds with `merge_queue_locked: true`.
- The `branch` default rarely matches a target repository; callers always pass it.
- On `dry_run`, `commit_sha` is the local, unpushed commit.

## Related

- [Application Update Flow](application-update-flow.md)
- [Release Preparation Flow](release-preparation-flow.md)
- [Post-Release Bump Flow](post-release-bump-flow.md)
- [Dependency Refresh Flow](dependency-refresh-flow.md)
