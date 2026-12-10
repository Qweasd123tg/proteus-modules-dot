# W183 · Preflight all cached release worktrees before moving any pin

Desktop `97b0cf76ef8d664cb888bf399030db1a493a71ac`. Dot reviewed at `3aa144625380ff42f07b9fdf44445a02eb728862`. Packaging only; no upstream repository changes.

`scripts/release.py prepare` used to fetch and detach Core, Modules and Extensions in order, and export their paths, even with local tracked or untracked work in the managed checkouts. Git carries nonconflicting edits across checkout, so a successful prepare did not imply that the clean-tree requirement of the subsequent release check could be met. Worse, it had already moved the whole set of pins. Preflight the existing managed checkouts with the same dirty-state routine used by the release gate *before* the first fetch. Report the component; never reset, stash, delete or auto-resolve user files. Cold setup has no added Git status call; warm prepare has one additional local status per existing checkout. Fetch, origin validation, revision verification, detached checkout and the later release gates are retained.

## Evidence

Real Git, three temporary local file:// source repositories, two complete sets of valid commits. Prepare the first set, publish three new commits, then leave either a modified tracked license or an ordinary untracked note in the last managed checkout. Stock: both calls returned success, all 3 HEADs and 3 FETCH_HEADs advanced, and GITHUB_ENV grew 309→618 bytes in this fixture. Patched: both calls stopped with `dirty: extensions`, zero HEADs or FETCH_HEADs moved, env remained byte-identical at 309 bytes and both edits survived. After resolving the edit, an ignored scratch file did not block a normal update of all three pins. The early check is not a multi-checkout transaction against concurrent external edits.

`python3 -m unittest test_release.ReleaseSourcesTests test_release_source_resolution` (from scripts): 25/25 on the exact base, 27/27 stacked with #0710 and the published #0772-after-#0710 variant. Clean and stacked apply, and `git diff --check` passed. These were local fixture release-preparation runs, not external GitHub traffic, full package builds or user checkout mutations.
