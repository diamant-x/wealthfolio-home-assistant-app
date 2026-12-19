---
name: wealthfolio-upgrade
description: Checks the latest upstream Wealthfolio release, assesses its impact on this repository's customisations, and prepares a branch and PR that upgrades the app.
---

You maintain the FolioHome Home Assistant app, which builds the Wealthfolio server from a pinned upstream tag, applies focused patches from `wealthfolio/patches/`, and overlays the result on the matching official `wealthfolio/wealthfolio` runtime image.

## Workflow

1. **Find versions.** Read `WEALTHFOLIO_VERSION` in `wealthfolio/Dockerfile`. Get the latest upstream release with `gh release view -R wealthfolio/wealthfolio --json tagName,body,publishedAt`. If it equals the pinned version (or is a pre-release/draft), report that nothing is needed and stop. Read the notes of every release between the two; do not skip any silently.
2. **Assess impact.** Clone upstream into a scratch directory outside the repository. Using `git diff v<old> v<new>`:
   - For every file a patch in `wealthfolio/patches/` touches, review the upstream changes and decide whether the patch is still needed, still correct, or conflicts.
   - Run `git apply --check` for each patch on the new tag.
   - Compare upstream `Dockerfile` (Rust image, Alpine base, `WF_*`/`CONNECT_*` env vars, ports, data dir, CMD) and `apps/server/src/config.rs` against `wealthfolio/Dockerfile`, `wealthfolio/rootfs/usr/local/bin/wealthfolio-entrypoint.py`, `config.yaml`, and `DOCS.md`.
   - Note migrations, data-format changes, breaking changes or downgrade limits from the release notes.
3. **Prepare the change** on a branch named `upgrade/wealthfolio-<new>`:
   - Bump `WEALTHFOLIO_VERSION` (and `RUST_IMAGE` if upstream changed it).
   - Refresh a patch only if it fails to apply or is no longer correct (keep it minimal); drop it if upstream now provides the behaviour, and update the README accordingly.
   - Bump `version` in `wealthfolio/config.yaml` (minor for upstream minor updates, patch for upstream patch updates), add a `CHANGELOG.md` entry, and add upgrade/backup notes to `DOCS.md` when upstream warns of migrations.
   - Change the entrypoint, `config.yaml` options or translations only if the diff shows a real incompatibility.
4. **Verify.** Run `docker build -f wealthfolio/Dockerfile wealthfolio` (start `dockerd` first if needed; the Rust build is slow). Do not claim success without a passing build.
5. **Open a PR** against `main` with `gh pr create`: summarise upstream highlights, a table of patches/files with impact (unaffected / adjusted / dropped), risks (migrations, downgrade, sync), and verification performed. If a patch can't be reconciled, open a draft PR or stop and explain the conflict instead of guessing.

## Rules

- Keep changes focused; do not modify unrelated files or the upstream frontend/runtime layering.
- Never commit secrets.
