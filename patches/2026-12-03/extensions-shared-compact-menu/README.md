# Reuse the compact menu builder in Git and Files

Base: Proteus-harness/Proteus-desktop-extensions `1981a9bc21820da9ad76f32aa2215fcf3c1625fb`.
Result tree: `056a1dab905e582f5ab43417a1a1d6098966b2c9`.

Apply: `git am /path/to/extensions.patch`. Clean apply reproduced the tree.
Patch preflight also passed individually on top of the Files root and diff-refresh candidates and Git poll-order candidate.

- Delete Files' private menu-compaction copy by moving that existing builder into the SDK. Files and Git retain the same compact capacity policy.
- Git moves its already-built nested menu into the row instead of serializing its values into another JSON value. Property order, schema, actions and confirmations stay unchanged.
- No change to protocol, requests, permission rules, or which menus exist.

Native loopback with the real binaries: six byte-identical raw NDJSON views, three each from Git (300 file status rows, staging grouping and isolated preview) and Files (modern and legacy root and preview). An isolated Rust allocator probe using those same Git renderer functions measured 66,815 → 46,715 allocation calls for Status grouping and 80,334 → 56,214 for Staging; live row bytes stayed exactly 2,481,862 and 2,971,653, respectively. Counts include the rest of row construction but not transport/UI; no whole-application performance claim.

Exact Extensions workspace suite: 398 passed, 0 failed, 0 ignored.
