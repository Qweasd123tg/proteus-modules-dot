# ARCH193 Build — adjacent staging by default (#0945)

**READY for exact source application and scoped tests.** The existing `package_publication.staged_file` helper owns the usual directory choice now: create the temporary file tree beside the destination. The source-archive exporter and smoke-receipt writer stop passing a second copy of `destination.parent`. The Portable archive caller still opts into **`directory=BUILD`** explicitly, now via a keyword-only option. In particular, an inherited legacy package version can generate a nested filename, so silently using that filename's parent for Portable would change the existing stage boundary. No new helper/import/caller and no path validation change. Existing prefixes, temporary names, permissions, closed-file-before-rename sequencing, link handling, lock scopes, checksums, checks and exceptional cleanup are all unchanged.

Build **+6/−6** (zero LOC), products and tests unchanged. This removes two redundant inputs (not a measured speed or memory improvement). The directory override is used by exactly one existing caller, with identical root and semantics.

## Exact targets

Fresh Desktop `79d696480e825f2f0c97019085c9fc58bfaeb492`, Dot `152c0b1860bd131ea808373054ee7f126eb3f45c` through #0939, all **117** canonical Desktop predecessors verified. Unmodified Core pin `438d692256c7ba7816752ce707d71127a6ceed73`.

| Input | Patch / SHA-256 | Before tree | After tree |
|---|---|---|---|
| Current | `build-stage-adjacent-to-destination.patch` / `5a85dd4dd703acdb7b940031803074797db7768c1ca18c7ae20646b958d414c2` | `6ed4ef1c6c603f047265efbe81ee880250018898` | `4d63b49fcea767c5cc75062c61949b4f702c1cc1` |
| Full ordered archive through #0939 | `build-stage-adjacent-to-destination-after-0939.patch` / `2437e5b15e748484eb14d68c9b025bf18f439e95e2668b0853be16a32c9890b2` | `6aec88c27f1b945673be9af92e3b0a65f26c6059` | `61db64bca9acf7f171a6ca01e7689b44d80cb2e9` |
| First reusable helper, archive prefix through #0539 | `build-stage-adjacent-to-destination-first-owner.patch` / `4351b6a8eb5c61c9c0d4ab0a4c1ed720ac0603f71ba9b624ac14e8a66d2fbfd7` | `cc765ef18f2b6f28aa1716490f4e105bf59e3f03` | `8a3d183a85b3b63d24d703fb0593ebd66e88b549` |

Apply only the variant for the chosen lineage. Pristine `8814d334` is explicitly **not** an input: it has no shared `staged_file` until #0539; the strict application refusal is tested. Verified forward, duplicate refusal and exact reverse on all three inputs, and strict reversal of all 117 ordered predecessors back to pristine. Historical contextual variants preserve the already applied archive cleanups.

## Evidence

31/31 existing native Python tests on each side of each input, both AB/BA and Python 3.12.16/3.13.5 (24 runs). One common sequence of test IDs and byte-for-byte equal artifacts/observations in **21 cases ×12 A/B comparisons**. Included real local pinned Git export, gzip/tar and atomic file replacement, chmod, symbolic/hard links, FIFO and ordinary file output; no Rust or Desktop build. Per trace: 24 temporary-directory creation attempts (including failure), 13 final replacement attempts (including failure); identical path/prefix, mode, content, exceptions, original inode retention and cleanup. There were 11 successes and 10 expected failures.

The witness exercises new/existing sources, rejected source pin, absent adjacent parent, induced partial report write, close/replace errors, nonwritable report, report target through existing/dangling symlink, direct nonregular/hardlinked delivery, Portable permission preservation, and a legacy nested Portable output staged under BUILD. It normalizes only the fixture root and ephemeral tempfile suffix, keeping the failing parent/prefix and errno. All temp paths were gone, and previous files/inodes retained on rejected paths. Three mutations were refused on both interpreters: making the default a global temp directory, dropping Portable's explicit scratch root, and renaming over a hardlinked report instead of retaining its existing direct write.

No full package build, real release/publication, dependency download or push. Warm Core live HTTP A/B disk estimate is documented separately in `milestone-disk.md`; no new HTTP run or build provenance is claimed.
