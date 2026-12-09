# Platform Post-Release Bump

**Workflow**: [`platform-post-release-bump.yml`](../../workflows/platform-post-release-bump.yml) in `folio-org/kitfox-github`
**Type**: `workflow_dispatch` orchestrator (Kitfox-team operated)
**Per-app worker**: [`post-release-bump-flow.yml`](../../workflows/post-release-bump-flow.yml) in the same repository (component reference: [post-release-bump-flow.md](../post-release-bump-flow.md))

The workflow was previously `post-release-bump-orchestrator.yml` in `platform-lsp`. It now runs in `kitfox-github`. Only Kitfox team members and organization admins can run workflows there, so there is no separate approval job.

This document is the operator runbook: when to fire the orchestrator, what inputs to supply, how to read the results, and how to recover from partial failures. For per-app worker internals (failure-reason codes, the bump sequence, auth scoping), see the flow doc.

## When to Run

Fire this orchestrator **after** [`platform-release-preparation.yml`](platform-release-preparation.md) has cut the release branch (e.g., `R1-2026`) from `snapshot` and **after** all team release-prep tickets have landed their constraint updates on the new release branch. At that point every app's `snapshot` branch still carries the same `pom.xml` version as the freshly-cut release branch, which causes:

1. **FAR collision** — descriptors built from `snapshot` would publish under the same coordinates as the release artifacts.
2. **Branch identity loss** — new snapshot work needs a forward-moving version lineage.

This orchestrator resolves both by, for each app in scope, reading the project version from the release branch's `pom.xml`, computing `<major>.<minor + 1>.0-SNAPSHOT`, and committing that bump directly to the `snapshot` branch.

The orchestrator is **reusable for future releases** — `release_branch` is an input, nothing is hard-coded to a specific release.

## Architecture

```
[orchestrator: kitfox-github]
  setup ──→ bump (matrix) ──→ dependency-refresh (matrix) ──→ collect-results ──→ slack_notification ──→ workflow-summary
                              │                              │
                              │                              └──→ [flow: kitfox-github, per app]
                              │                                     prepare-refresh ──→ commit-refresh ──→ upload_results
                              │
                              └──→ [flow: kitfox-github, per app]
                                     prepare-bump ──→ commit-bump (commit-and-push-changes.yml) ──→ upload_results
```

Two matrix phases run in series:
1. **`bump`** — each app's `pom.xml` project version on `snapshot` is bumped to `<release-major>.<release-minor + 1>.0-SNAPSHOT`.
2. **`dependency-refresh`** — each app's `application.template.json` dependency constraints are refreshed when a dependee's major changed during `bump`. Runs regardless of bump's success (per-app preflight handles its own errors). Stale-only — constraints that still semver-match are left untouched.

### Why an orchestrator and a flow?

Mirrors `platform-release-preparation.yml` calling `release-preparation-flow.yml`. Both live in `kitfox-github`; the orchestrator calls the flows by local path (`./.github/workflows/...`). The orchestrator owns "which apps and which release"; the flow owns "how to bump one app".

### Platform repository, secrets and permissions

- The `setup` job checks out `folio-org/platform-lsp` at `<release_branch>` (`persist-credentials: false`) and reads `platform-descriptor.json` from it.
- The workflow default is `contents: read`. The `bump` and `dependency-refresh` jobs grant `contents: write` to the flows.
- Secrets and variables come from `kitfox-github`:
  - `EUREKA_CI_APP_KEY` (secret): passed explicitly to `post-release-bump-flow.yml` and `dependency-refresh-flow.yml`. The flows use it with `vars.EUREKA_CI_APP_CLIENT_ID` to create a GitHub App token.
  - `EUREKA_CI_SLACK_BOT_TOKEN` (secret) and `GENERAL_SLACK_NOTIF_CHANNEL` (variable): Slack notification.

### Why direct commit to snapshot, not a PR per app?

The bump is a one-line, mechanical edit to `pom.xml`. App `update-config.yml` files already specify `branches.snapshot.need_pr: false` for routine snapshot updates. Reviewer overhead × 40 apps is not justified for a deterministic transformation that is fully reproducible from the inputs (`release_branch` → target version). The audit trail lives in the commit message (which references RANCHER-2951 and the release branch). If a future release calls for PR-based review, swap the per-app worker's `commit-bump` job for `commit-and-push-changes.yml` + `create-pr` without touching the orchestrator.

## Inputs

| Input | Type | Required | Default | Notes |
|---|---|---|---|---|
| `release_branch` | string | yes | — | Validated against `^R[0-9]+-[0-9]{4}$` (e.g., `R1-2026`). Drives both descriptor lookup (`platform-descriptor.json@<release_branch>`) and per-app target-version computation. |
| `additional_apps` | string | no | `''` | Apps absent from `platform-descriptor.json` that should also be bumped (comma/space/newline-separated). Used for the RANCHER-2882-pattern apps (`app-rtac-cache`, etc.) and for retry-after-fix workflows. Validated against `^app-[a-z0-9-]+$`. |
| `excluded_apps` | string | no | `''` | Apps to drop from the final list (comma/space/newline-separated). Validated against `^app-[a-z0-9-]+$`. Use this to skip apps that aren't yet ready (e.g., `app-z3950` until RANCHER-2917 onboards it). |
| `dry_run` | boolean | no | `false` | When true, runs preflight + version compute + pom edit, but no commit/push and no Slack notification. The step summary and per-app result artifacts still emit. |

## App Scope

The setup job determines the target list as:

```
final = (descriptor_apps ∪ additional_apps) \ excluded_apps
```

- **`descriptor_apps`** = `[.applications.required[].name, .applications.optional[].name]` from `platform-descriptor.json` in `folio-org/platform-lsp` on `<release_branch>`, filtered to names matching `app-*`.
- **`additional_apps`** = the input list, validated against `^app-[a-z0-9-]+$`.
- **`excluded_apps`** = the input list, validated against `^app-[a-z0-9-]+$`. Removed last; an excluded app cannot be smuggled back in via `additional_apps`.

If the resulting list is empty, the orchestrator fails with a clear error. The full final list is logged at the start of the run for operator review — **read it before letting the matrix proceed** if you have any concerns about scope.

## How to Run

1. Confirm `platform-release-preparation.yml` has completed for `<release_branch>` and that team release-prep tickets are merged.
2. Verify `platform-descriptor.json` in `platform-lsp` on `<release_branch>` reflects the actual release scope (see Troubleshooting → "Stale descriptor" below).
3. In `folio-org/kitfox-github`, navigate to **Actions → Platform Post-Release Bump (Orchestrator) → Run workflow**.
4. Supply inputs (typical Trillium run):
   - `release_branch`: `R1-2026`
   - `additional_apps`: `app-rtac-cache` (and any other RANCHER-2882-pattern apps in scope)
   - `excluded_apps`: `app-z3950`
   - `dry_run`: **`true`** for the first invocation
5. Watch the `setup` job logs to confirm the resolved app list is correct.
6. Once dry-run passes cleanly, re-dispatch with `dry_run: false`.

## Reading the Results

### Run summary

Generated to the GitHub Actions step summary. Two phases, each with three sections:

**Bump phase:**
- **Bumped** — apps whose `pom.xml` received a commit (links to `snapshot` tree + new version).
- **Bump Skipped** — apps already at or above the target.
- **Bump Failed** — apps that failed at any stage.

**Dependency refresh phase:**
- **Templates Refreshed** — apps whose `application.template.json` got at least one stale constraint updated (with the count of refreshed entries).
- **Refresh Skipped** — apps whose constraints all still semver-match (`skipped_reason: no_stale_deps`).
- **Refresh Failed** — apps that failed at any stage (e.g., missing template, unreadable dependee pom).

### Slack notification

Single aggregate message to the channel configured at `vars.GENERAL_SLACK_NOTIF_CHANNEL`. Color `good` only if both phases have zero failures; `danger` otherwise. Includes counts for both phases plus a section listing refreshed apps with their refreshed-constraint counts. Suppressed entirely when `dry_run: true`.

### Per-app result artifacts

Each app's bump flow emits a `result-<app>.json` artifact (status record for the bump). Each app's dependency-refresh flow emits a `deprefresh-<app>` artifact containing `<app>-deprefresh.json` (status record + the list of refreshed constraint entries). The orchestrator's `collect-results` job consumes both via separate download patterns (`result-*` and `deprefresh-*`). Schemas documented in the respective flow docs.

### Dependency refresh phase — operator notes

- **When it runs**: immediately after `bump` matrix completes, regardless of bump's success (per-app preflight handles its own errors).
- **What it does**: for each app, walks `application.template.json` `.dependencies[]`, fetches each dependee's current snapshot version, and rewrites the constraint to `^<dep-major>.<dep-minor>.0-SNAPSHOT` if and only if the existing constraint's major no longer semver-matches.
- **What it does not touch**: `<app_name>.template.json` (only `application.template.json`), and any constraint whose major still matches.
- **Idempotency**: re-running on the same target_branch with no stale constraints resolves all apps to `status=skipped, skipped_reason=no_stale_deps` — zero commits.

## Concurrency & Parallelism

- **Concurrency group**: keyed on `release_branch` — the same release cannot be bumped twice in parallel. Different releases (theoretical) are independent.
- **`max-parallel: 10`** on the matrix — balances throughput against GitHub API rate-limit headroom.
- **`fail-fast: false`** — one bad app does not stop the rest.

## First Run / Verification

Walk these phases before relying on this orchestrator for any production release:

**Phase A — static checks**: `actionlint` and `yamllint` on both workflow files locally.

**Phase B — single-app dry run**: dispatch with `release_branch=R1-2026`, `additional_apps=app-platform-minimal`, `excluded_apps` containing every other descriptor app to narrow to one app, `dry_run=true`. Verify the step summary lists `app-platform-minimal` as "would bump" with the expected target version. Confirm no commit landed on `snapshot`.

**Phase C — single-app real run**: same trigger with `dry_run=false`. Confirm a single commit on `app-platform-minimal/snapshot` whose `pom.xml` carries the expected `<version>`. Re-run with the same inputs to verify idempotency (status `skipped`, no second commit).

**Phase D — two-app smoke**: dispatch for two apps in parallel; one should `skip` (left over from Phase C), one should `success`. Confirms `fail-fast: false` and parallelism behave correctly.

**Phase E — full release run**: clean `excluded_apps`, set `additional_apps=app-rtac-cache`, `release_branch=R1-2026`. First with `dry_run=true` to confirm preflight passes for all 40 apps; then with `dry_run=false`. Recovery: feed any failed apps back via `additional_apps` once the root cause is fixed.

**Phase F — post-bump verification**: spot-check 3 apps on the next snapshot CI cycle to confirm the new version publishes to FAR cleanly.

## Troubleshooting

### Stale `platform-descriptor.json` on the release branch

If the descriptor on `<release_branch>` lists fewer apps than the actual release scope, `setup` produces a sub-scope list. Two options:
- **Preferred**: update the descriptor on the release branch to reflect the actual scope; re-run the orchestrator.
- **Workaround**: list the missing apps in `additional_apps`. Suitable for ad-hoc fixes; not a substitute for a correct descriptor.

The `setup` job logs the final app list at start-of-run — review it before the matrix proceeds.

### Snapshot already bumped manually

The flow's idempotency check (numeric tuple comparison) handles this: status `skipped`, no commit. Snapshot is never downgraded.

### `pom.xml` version on the release branch isn't clean SemVer

If the release branch's pom carries an unexpected version format (e.g., `-RC1`, build metadata, `-SNAPSHOT`), the app fails with `pom_invalid_release_version`. The bug is on the release-prep side, not here. Investigate the release-prep run for that app before retrying.

### App in scope but missing from the descriptor

This is `app-rtac-cache`'s situation by design — RANCHER-2882 keeps it out of `platform-descriptor.json`. Use `additional_apps`.

### Partial failure — some apps succeeded, others didn't

`fail-fast: false` means the matrix completes regardless of individual failures. Read the run summary's "Failed" section, fix the root cause for each (typically a missing branch, missing descriptor entry, or a malformed pom), then re-run with the failed apps in `additional_apps` and the successful/skipped ones in `excluded_apps`. The flow's idempotency check makes re-running over already-bumped apps a no-op anyway, but narrowing keeps the run small.

## Related Workflows

- `platform-release-preparation.yml` — cuts the release branch this orchestrator depends on. See [`platform-release-preparation.md`](platform-release-preparation.md).
- `platform-application-update.yml` — the routine module-version updater. Different concern: it bumps module versions inside `application.template.json`, not the project version in `pom.xml`. See [`platform-application-update.md`](platform-application-update.md).
- `post-release-bump-flow.yml` — per-app bump worker. See [`post-release-bump-flow.md`](../post-release-bump-flow.md).
- `dependency-refresh-flow.yml` — per-app dep-refresh worker. See [`dependency-refresh-flow.md`](../dependency-refresh-flow.md).