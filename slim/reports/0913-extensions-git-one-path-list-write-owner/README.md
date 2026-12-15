# ARCH188 — one Git path-list write owner

Git row checkboxes and section checkboxes decide what to do from different
sources: a staged/unstaged row can override whole-file status, while a section
chooses a direction from its membership and only submits the corresponding
paths. Neither has to construct its own HTTP request. They now share the
path-list writer with the explicit Stage/Unstage/Discard action. It maps the same
three names to the same endpoints, rejects the same empty slices, and sends
the same ordered path array. The explicit “all” action remains a different
request ({all:true}), not an empty path list. The tracked-only discard still
borrows its paths from the current snapshot and creates the payload before
the mutable host submission; we do not clone that snapshot to reuse the helper.

The selection update, row recognition, grouping, status truthiness, original
path strings and order, duplicate paths and mixed JSON filtering for explicit
actions, SDK session/origin and command authorization, pending mutation gate,
HTTP timeout, mutations and result handling all stay in their original owners.
No change to public types, extension features, manifests, or published worker
protocol. Production: +26/−28 Rust lines (−2), removes two route/payload
assemblies and an extra section-navigation wrapper. No performance claim.

## Exact applicability

| Source | Before tree | After tree |
|---|---|---|
| Latest Extensions cb20fdc002bda77c44e9e1041b15c18b7e4bd4f5 | 7914ffb417a3af972b70388800ad880877285366 | 62baaf340b351c45ec9739cdfea0ef3f5b793133 |
| Bare archive Extensions a9a1b478530104319ee2ade4dd09c912d23bab68 | d1056525568c8a27e011429b6a21a6823b9aa9db | c618a9240ba8567c11f7a1d87a053986a4eeb0bc |
| Archive through #0907 | 2450bf791d1dee5f4a830159ca83f84f99d4bffd | 8af449797e9fde9e125997811029595fe38e11e8 |

The primary patch is identical for all three. Forward/reverse with
`--whitespace=error-all` returned the exact original Git trees; whole tracked
worktrees also compared to the latest/stack index. The archive applies 81
applicable Extensions entries from Dot a1e9676a18b68ab1388abc22a2e4e5e86f17afe9
(through #0907); it selects the #0877 archive fixup, and does not import the
optional Markdown fix. The bare archive is an additional applicability check,
not a separately compiled worker.

## Verification

- Rust 1.100.1, Cargo locked/offline: `cargo fmt --check -p extension-git`
  and 114/114 tests both ways on current Extensions; 115/115 both ways
  on the archive (458/458 total). The existing deprecated SDK atomic warning
  was unchanged. Each actual wire run checked the exact **debug** executable SHA from its source/worktree (not an installed Desktop).
- `staging-wire.py /path/to/git-package /path/to/extensions/tests/wire.py`
  uses the built Rust extension on its actual stdin/stdout with an isolated
  authenticated loopback HTTP fixture. No actual repository, git subprocess,
  remote, or user's data was written.
- Two repeats for each of current-before/current-after/stack-before/stack-after:
  31 cases per repeat (248 checked). Each had 22 POSTs with identical URL
  including the session query and body bytes, ordered, 2,413 bytes
  SHA-256 `4c2ee0a7869263974e2f70f563318d5027131952d35785f988049e52ff54da96`.
  This includes mixed staged/unstaged and conflicts, named sections, empty
  sections/action payloads, malformed and duplicate items, punctuation/Unicode
  paths, ordinary and bulk actions, and a modelled backend 409 refusal.
- Captured 37 actual stdout frames / 431,235 bytes per repeat after the
  branch menu and the head-parent lookup both finished. All 8 repeat streams
  retained their raw exact order and bytes (SHA-256
  `8608927d5b6433caf90b5cd783904d7e48eb13ee3d23acfe8e18b1965e36b33d`).
  An earlier probe captured partially loaded independent footer components
  at different times in repeated runs of the same old artifact; the report
  does not claim byte identity for unfinished asynchronous snapshots. The
  barrier waits for real widget fields; it does not rewrite or drop parts
  of the captured frames.
- Neighbor controls: author/inspector 16 frames and 30 reads, 33,827 frame
  bytes (SHA-256 `f8f203c5ce0315b61bea86b3e5200a1581dd7d32eca09b9e374db89db94df4fd`);
  graph 9 frames and 9 reads, 163,082 frame bytes (SHA-256
  `0f39ac46a42fffd9aa6a19c614b599d58309aa950296b8556b50ffae19e201ca`).
  Each adjacent digest agreed in all 8 repeats.
- No product GPUI, real app-server, full workspace, release build, latency
  benchmark, or whole-application memory claim.
