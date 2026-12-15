# ARCH178 Core: no staged branch-row vector

The workspace branch endpoint no longer collects borrowed DTO rows in a
`Vec<Branch>` merely to encode them. The existing row serializer writes to one
private response buffer as the fixed-width Git frames are parsed. Current branch,
row order and field order, optional and escaped text, and the truncation flag
remain byte-identical. Empty lines do not count. An incomplete last line is cut
before UTF-8 replacement. The entry cap still stops before parsing an extra
complete row, and malformed rows inside the cap still return the original error
rather than a partial body. Git commands, captured byte limit, repository scope,
HTTP route and error/ACK/lifecycle handling are unchanged.

A single private response function loses one intermediate representation; the
small fixed JSON object framing is explicit and every dynamic field still uses
serde. There is no new test code or framework in the product patch.

## Exact application

Core current `438d692256c7ba7816752ce707d71127a6ceed73`; Core historical
`ef797c48ce4b10e39b821d90f50b45593b26ff4d`; Dot
`e4987d9873f5a147f01cc8d978d6e49050c33b80` through #0849.
23 strict checks applied and reversed byte-for-byte; see `trees.log` for
bare, current, current-pending, full history (73 prior Core changes), and
intermediate stacks. Nine still-pending patches on current: #0799, #0805,
#0811, #0817, #0822, #0827, #0833, #0839, #0844. #0631 is absent, and the
optional legacy fixes are only checked at their compatible #0793 base.
No repo checkout or remote mutation.

| Base | Exact before tree | Exact after tree |
|---|---|---|
| Current | `7b87982e7c0ffe4a26130b460ee4e1d23c0de52b` | `c13d58ee1770c794febb182ad2d8a837e673fa89` |
| Current +9 | `638d5b7a973fa984d25ee8f23a470067c5df8427` | `f47215e40654e94be4a3e3856866f13e92829380` |
| Historical stock | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `b67c4cb6e0f5920ee1f7f43bf109c9096e1474dc` |
| Historical full | `fed1ee4ac7ff7edf5507b515cefdb1703d58ed0f` | `f0aefef03a6c22813919e9549813d0dfe836dade` |

## Proof and scope

Native Rust 1.100.1 against the actual encoder, branch route's Git read owner,
bounded command launcher, serde types, and exact source tests. Per side on
four bases: 1,184 independent synthetic comparisons (782 outputs, 402 matching
errors), three existing native tests, six local real Git 2.56.1 fixture results
plus the missing-directory launch failure. Fixtures cover empty and non-Git
folders, current/upstream and detached branches, large row count, real bounded
stdout, nulls, invalid UTF-8, Unicode and quoted names. Actual row cap delivered
1,000 branches; byte cap delivered 592 complete branches and no partial one.
These repositories are created locally and deleted by the runner; no provider,
credentials, external Git remote, isolated scope change, full Cargo/HTTP/GUI
build, or workspace approval was involved. The unchanged launcher's status/diff
safety entry is not modeled as successful; the harness fails if invoked.

All eight wire digests match:
`e201dc7d6978ac8bb034e734b12b83ccebe1958c7f106eec32126ca578e622e1`.
Both negative mutations (changing parsed times, or reading a record beyond
the cap) fail the independent oracle.

Phase-local allocator instrumentation, 1,000 rows:
- 24 → 15 allocation/reallocation requests; 533,568 B → 370,048 B
  of cumulative requested sizes.
- Additional accounted live-allocation peak 208,000 B → 126,056 B
  (−81,944 B / −39.4%) relative to the already-owned input buffer.
- Exact same 106,645 encoded bytes and same accounted retained delta after
  both formats (98,328 B relative to that input).
- No claim about transient internals of realloc, timing, process RSS/PSS,
  chat readiness, or whole-application memory.

Reproduce: `python3 -B arch178-core/verify.py` and `bash arch178-core/run.sh
current-before current-after bare-before bare-after current-pending-before
current-pending-after archive-before archive-after negative-limit negative-time`.
`native-final.log` contains the complete results.
