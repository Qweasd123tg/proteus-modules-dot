# ARCH165 · Core installer: one launcher template

Core `ef797c48ce4b10e39b821d90f50b45593b26ff4d`, Dot `bcb32f377e7c9db8f42631c51a78bfda44e31210`. Candidate only. Original worktrees and remotes are unchanged.

`install.sh` defines the shared shim preamble (shebang, strict shell mode, fallback home) and executable mode once. The CLI and provider bodies stay independent: the CLI prepends the selected runtime paths, and the provider management command does not change PATH. Both use the same `current` symlink dynamically. The existing `cat` and `chmod` commands, trap setup, staging/publication order and config ownership are unchanged. **+10/−12 = −2 shell lines.** No new external runtime or change to protocol/authority.

## Native checks

Test the real installer with `/bin/sh` and `/bin/bash` on Linux. Builds, Node installers, and installed executables are isolated synthetic fixtures, not a real distribution build; the generated launchers themselves actually execute.

- `shim_probe.py`: **12 successful installs, 48 actual launcher invocations, 16 injected generation failures per variant**. Checks explicit and default homes, three umasks, both exact file bodies and mode 0755, argument boundaries (including empty, spaces and Unicode), independent PATH rules, propagation of subprocess statuses, and switching both already-installed launchers to a different `current` snapshot. Failures at each of the two `cat` and `chmod` operations preserve prior release, cleanup paths, exact statuses and diagnostics. The focused launcher probe also matches in reverse variant order. Normalized receipt: `e7fc30fee3ff61b4e3bcb87136509875e2d0a7b6d874b4ec42f4134012e3cf5d`.
- Existing `scripts/test_install_staging.py`: 5/5 per variant. Reuse the separate ARCH156 driver: **52 staging/replacement/cancel cases per variant** with date/PID/root normalization (GNU move, simulated BSD syntax, missing/dangling snapshots, staged failures and Linux shell signal cases). Receipt: `905a86947646a1236df1d6d4a4c147a561c01f9d5346cfa7c38edc9e1c468a13`.
- A throwaway mode-0700 mutation is caught independently by the expected launcher file-mode check. No real BSD OS test, Cargo build, external service, package download or desktop start.

```sh
bash run.sh stock chosen stack-stock stack-chosen
```

## Exact Git checks

`verify.py` pins the preceding files against the exact Dot revision, verifies both candidate orders, whitespace, reverse trees, changed paths and executable modes. The static config files are checked once from a mode/blob-identical source and shared read-only across local test slices. The actual scripts and repository spec used by each test are from its exact tree. Twenty-two pairs in `trees.log`. The 60-change compatible series includes #0726, #0729, #0735, #0741, #0747, #0755, #0762, #0766 and #0771. #0631 excluded; #0693 uses the #0682-compatible companion. Optional H/B/O fixes are separate.

| Core variant | Before | With patch |
|---|---|---|
| Stock | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `79ae97d1a38e597686f1d3e2f0ed35db956fad82` |
| Full series through #0771 | `62634016a55cc144e63da1254ca838f1d2d0c198` | `d5aa5d6b2094ee98004f813b76ea51618bf49e44` |
| With optional H/B | `ee819d004a19597837863caa821faa6c0fed4309` | `ea83272b150d94b4142f76a8dc07ab38e137bc2c` |
| With optional H/B/O | `82f6d25192415bb16dd65207bab22e2370064219` | `a470d80ab0a372700128c6a34660c9a02738c0a0` |

Before the tests, verified and reclaimed **442,368 allocated file bytes** of identical idle config copies in my ARCH156 fixtures. Their canonical fixture copy remains for both exact restoration and these tests. No other lane, original tree or resident build artifact touched. The small lab is net-negative on scratch. Four observed bytecode caches were regenerated in memory, matched byte-for-byte and removed; subsequent test invocations prevent them. Temporary fixtures are removed on exit.
