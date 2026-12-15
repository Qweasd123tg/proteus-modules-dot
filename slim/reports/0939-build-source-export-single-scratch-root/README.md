# ARCH192 Build — one private root for source export (#0939)

**READY for exact source application and scoped checks.** The source-export scratch directory was private already. Its extra `sources/` child existed only to mirror the archive label. Use the scratch root directly: the tar entry is still named `sources` by `arcname`. The committed-source reader, Git archive argv/prefix, checked commit, `filter="data"`, one-component-at-a-time lifetime, normalized tar headers and the *separate* same-filesystem publication stage are unchanged.

Build script **+1/−2** (−1 line); product runtime, fixtures and coverage unchanged. A local observer saw exactly **one extra `Path.mkdir` per archive invocation before, zero after** for this wrapper. This is one level less in scratch and one directory operation, not a startup/RAM/real-release timing result. The safety boundaries between Git input and staged output remain distinct.

## Exact bases and artifacts

Fresh Desktop `79d696480e825f2f0c97019085c9fc58bfaeb492`; pristine `8814d334d39484e34da734d324d1e34ff415cc53`. Dot `541a97c970bb9230f2afdb3627871a924d88853d` through #0933. All 115 canonical Desktop predecessors verified. Core pin `438d692256c7ba7816752ce707d71127a6ceed73` untouched.

| Input | Patch / SHA-256 | Before tree | After tree |
|---|---|---|---|
| Fresh | `build-source-export-single-scratch-root.patch` / `8fe149a6345d151e41ec1af26432ef49cab74521c9cfd75355ee25b794d8233a` | `6ed4ef1c6c603f047265efbe81ee880250018898` | `8f5dfc16fc0e4b18e2f98b4c2146c7afde6fe553` |
| Archive after #0933 | Same main patch | `baf851bec2cc88610521843a2078507e6224fcd6` | `cafda63d1103620366c4730cb506c43b6a4c660d` |
| Pristine | `build-source-export-single-scratch-root-old-stock.patch` / `8fd26ef67d083399577ee87744d5edd0fc5b14a77a95d73f5e94aec52408a246` | `b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64` | `67aa206467ae06c0814f9e9e15b036bc9266485a` |

Select one patch. The pristine variant only differs in surrounding context (file-stage helper introduced later) and blob headers. Strict whitespace, checked apply/reverse, double-apply refused. Reversing all 115 canonical predecessors restored pristine.

## Evidence and limits

* **18/18 existing tests** on all three bases and both sides, CPython 3.12.16 and 3.13.5, both AB/BA orders. **12 exact cases per A/B pair**, with a real `git archive` subprocess and real tar/gzip/atomic filesystem operations on small local committed fixtures, not a full bundle. Trace JSON and child stderr agree across all 24 runs; the only intended scratch-layout difference is traced separately.
* 47 Git archive attempts per trace, 45 extracted using `filter="data"`. Eight successful source archives, four failures retaining previous bytes and mode. The corpus covers empty/one/five source roots, reordered roots, an old pin despite a changed HEAD and dirty worktree, ignored data, executable/Unicode file names, an internal relative symlink, umasks 000/022/077, unknown first/last object, close failure and replacement failure. Archive membership, header normalization, expected committed bytes, modes, chronology and old-file retention are checked; no leftovers. Only one component is present in the extraction directory at once, as before.
* Three controls per interpreter reject reintroducing the nested scratch wrapper, using HEAD instead of the supplied revision, and dropping root-header normalization. Failure-path tests verify last successful archive remains visible and temp files are removed. No new behavior claim for unusable filesystem permissions, no hosted-release run, Cargo build, downloads or remote writes.

## Offline metadata note

Read-only inventory, not a successful `cargo metadata` run: the available Cargo/Rust tree is pinned to 1.100.1. Desktop 79d6964 records 1,050 registry packages in its all-target lock, 800 with neither a cached crate tarball nor unpacked source directory in the available Cargo cache. The exact Git dependency on Core 438d692 was not present in Cargo's Git cache database; the separate checked-out Core repository does have it. Full Desktop resolution has no offline proof and should have a complete verified cache prepared outside this run (or report the blocker). 800 is not a Linux-target download count. The Core lock has 267/267 registry artifacts locally and no Git lock entries, so it is a stronger offline candidate, but index entries and resolution were not verified. `--no-deps` is not evidence for a resolved locked graph. No cache updates or dependency downloads were attempted.
