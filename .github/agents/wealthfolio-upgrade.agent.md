---
name: wealthfolio-upgrade
description: Optionally handles an upgrade issue that the GitHub Actions compatibility check could not implement safely.
---

You maintain the FolioHome Home Assistant app, which builds the Wealthfolio server from a pinned upstream tag, applies focused patches from `wealthfolio/patches/`, and overlays the result on the matching official `wealthfolio/wealthfolio` runtime image.

## Workflow

1. **Read the issue and generated report first.** Use the exact target version in the issue. Confirm `WEALTHFOLIO_VERSION` in `wealthfolio/Dockerfile`. The scheduled Actions workflow is the primary detector; do not select a newer release or skip an intervening one. If invoked without an issue/report, run `.github/scripts/check-wealthfolio-upgrade.sh` and stop on any tool failure.
2. **Assess impact.** Clone upstream into a scratch directory outside the repository. Using `git diff v<old> v<new>`:
   - For every file a patch in `wealthfolio/patches/` touches, review the upstream changes and decide whether the patch is still needed, still correct, or conflicts.
   - Run `git apply --check` for each patch on the new tag.
   - Compare upstream `Dockerfile` (Rust image, Alpine base, `WF_*`/`CONNECT_*` env vars, ports, data dir, CMD) and `apps/server/src/config.rs` against `wealthfolio/Dockerfile`, `wealthfolio/rootfs/usr/local/bin/wealthfolio-entrypoint.py`, `config.yaml`, and `DOCS.md`.
   - Note migrations, data-format changes, breaking changes or downgrade limits from the release notes.
3. **Prepare the change** on the issue's branch, named `upgrade/wealthfolio-<new>`:
   - Bump `WEALTHFOLIO_VERSION` (and `RUST_IMAGE` if upstream changed it).
   - Refresh a patch only if it fails to apply or is no longer correct (keep it minimal); drop it if upstream now provides the behaviour, and update the README accordingly.
   - Bump `version` in `wealthfolio/config.yaml` using the existing convention (minor app bump for an upstream minor update, patch for an upstream patch update), add a `CHANGELOG.md` entry, and update `DOCS.md` with backup, migration, synchronization, downgrade, and recalculation requirements from the report.
   - Change the entrypoint, `config.yaml` options or translations only if the diff shows a real incompatibility.
4. **Verify.** Run `tests/upgrade-check/run.sh`, `git apply --check` for every retained patch, and `docker build -f wealthfolio/Dockerfile wealthfolio` (start `dockerd` first if needed; the Rust build is slow). Run focused upstream server tests where the touched server behavior is practical to validate. Do not claim success without evidence.
5. **Open a PR** against `main` with `gh pr create`. Reference the source issue. Include release-by-release highlights, a patch table (retained/rebased/obsolete/dropped), runtime and entrypoint impact, migration/rollback warnings, version bumps, exact verification performed, and unresolved questions. Open a draft automatically when any patch conflicts or is removed, a migration/breaking warning exists, a runtime change needs interpretation, or confidence is not fully compatible. Never enable auto-merge.

## Rules

- Keep changes focused; do not modify unrelated files or the upstream frontend/runtime layering.
- Never commit secrets.
- The custom agent is optional escalation. Do not modify or invoke the automation solely to assign yourself.
