# P4 / E2d61: pinned checkout check for a future paired package

This patch adds one dormant internal function, `require_release_source(source, expected_commit)`, to the existing Core `scripts/sources.py`. Its caller must already know the expected full commit ID independently of the selected filesystem path. The helper accepts only that top-level checkout, rejects tracked, staged and nonignored untracked changes, refuses skip-worktree/assume-unchanged entries, ignores caller Git root/index overrides and disables replacement refs. It checks the local Cargo.lock byte-for-byte against the pinned blob and returns commit ID, tree ID and SHA-256 of the lock. It doesn't use `rev-parse HEAD` as the source of the expected pin.

No call was added to `resolve()`, `build_module.py`, `install.sh`, or an installed executable. No release flavor was activated. Normal overrides and neighboring checkout selection are unchanged. This is deliberately not a proof of all Cargo inputs: use isolated source snapshots for the future paired build, lock external dependencies and build overrides, and pair this source record with E2d60's actual non-test binary features and executable hashes. A worktree clean check alone cannot exclude ignored files, tools or a modification after checking. Revalidate and check the staged executable bytes before publication. Keep a paired build opt-in and disable paired artifact reuse until its source data and exact feature sets are actually bound; no fixture/pilot in a released pair.

Exact Core base tree `734fb07354933d2e0393c3b494ac2a92f4b57498` → `cec60185516849a1ea2dc84cc1efe6e82b9322ff`. Verified both ways in a private Git index and checked whitespace. Six tests use genuine isolated synthetic Git worktrees. Seven existing builder-path tests passed with only the added helper present. No Cargo, installer, publication or user data access.

```sh
git apply /path/to/0001-check-release-source-pins.patch
python3 -B -m unittest discover -s scripts -p 'test_release_sources.py' -v
python3 -B -m unittest discover -s scripts -p 'test_build_module_paths.py' -v
```
