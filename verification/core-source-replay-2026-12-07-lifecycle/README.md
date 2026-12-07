# Rebuild the tested P6–P8 Core source tree from a clean upstream checkout

For a fresh Core checkout at
`5e41a387e676c2bdc5b0b2e457bc8c4e504ae33b`, the two
[previous pinned patches](https://github.com/Qweasd123tg/proteus-modules-dot/tree/25e35e79b119f4adb7b7bf3cb9d39f08c6b039ab/verification/core-source-replay-2026-12-07)
plus the one overlay in this directory reproduce the current combined native
test tree. Use the overlay **instead of** the three individual P6, P7 and P8
Core patches, not on top of them.

| Order | Patch | Expected staged tree |
| --- | --- | --- |
| 0 | Clean Core checkout | `62e25def59401c98bb742e0b6dce993c1d4c6052` |
| 1 | `0000-staged-core-baseline.patch` | `3150a71a29cd39a7801f69f047d3d2e2c31fd53c` |
| 2 | `0001-verified-core-changes.patch` | `be97b2d7444449c40cf0aee8de2aaa33bad0b887` |
| 3 | `0002-p6-p7-p8-after-native-cohort.patch` | `91cfc67c8df4f1a4de497ee5334f334363d4ac31` |

In your own clean Core copy, place all three patches in a separate directory.
Verify the listed checksums from that directory. Then, from the Core copy:

```sh
PATCHES=/absolute/path/to/the/three/patches
test "$(git rev-parse HEAD)" = 5e41a387e676c2bdc5b0b2e457bc8c4e504ae33b &&
test -z "$(git status --porcelain)" &&
git apply --index "$PATCHES/0000-staged-core-baseline.patch" &&
test "$(git write-tree)" = 3150a71a29cd39a7801f69f047d3d2e2c31fd53c &&
git apply --index "$PATCHES/0001-verified-core-changes.patch" &&
test "$(git write-tree)" = be97b2d7444449c40cf0aee8de2aaa33bad0b887 &&
git apply --index "$PATCHES/0002-p6-p7-p8-after-native-cohort.patch" &&
test "$(git write-tree)" = 91cfc67c8df4f1a4de497ee5334f334363d4ac31
```

All three applied and reverted in a separate, fresh Git repository initialized
from the upstream archive, with the exact trees checked at each step and no
candidate objects present before applying. No Rust rebuild was needed for
this replay. Reverse the three patches in reverse order for an untouched
base copy. If packaging, first commit the resulting tree in your local
Core branch; provide that clean commit as the Core source pin following the
[P9 packaging instructions](https://github.com/Qweasd123tg/proteus-modules-dot/tree/137afb434f0c70490ce2c82bc5cbcfc4fd8b9780/p9-cutover/pr22-keep-source-and-cargo-pins-separate).

The endpoint is the exact source tree from the
[17 native lifecycle and coordination tests](https://github.com/Qweasd123tg/proteus-modules-dot/blob/137afb434f0c70490ce2c82bc5cbcfc4fd8b9780/p6-long-resources/pr14-pr16-narrow-lifecycle-ownership/native.json).
The earlier 26 HTTP tests are attributed to their separate earlier snapshot,
not rerun as part of this source replay. This is not a Portable, not a
Desktop patch bundle, and not a release.
