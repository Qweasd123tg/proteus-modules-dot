# ARCH157 · Core examples: one initialization envelope

Status: candidate for the Dot patch stack. Core `ef797c48ce4b10e39b821d90f50b45593b26ff4d`, Dot `14864e915428198d3c45581d332da02fc390ac62`. Original working trees and remotes unchanged.

Four Python examples already share a dependency-free Component v1 transport. They each still described the same six incoming export fields, checked the same protocol version, and checked the same nonblank component ID. Move those three common rules to their existing owner, `examples/modules/component_runtime.py`. **+27/−57 = −30 example lines**, five files, no added dependency or new runtime path.

The compatibility-only `short_errors=True` setting reproduces tgrep's older two messages; it does not alter admissibility. The `_meta` check still precedes envelope shape, followed by version and component ID. Each caller still owns which and how many exports to admit, requested composition, duplicate detection, validation order (feature list versus config), and its own config/operation policy. No schema, manifest, method, stream, cancellation, host authorization, profile or installer change. Scope is the Python examples, not Rust Core or the SDK itself.

## Native checks

`probe.py` drives the actual agent worker, context preparation hook, ripgrep tool/provider and tgrep tool subprocess entry points, not transplanted functions. Per variant: 307 starts, 27 accepted and 280 refused with independent expected diagnostics, 18 ordinary post-init invocations, 24 local callback exchanges. Cases include shape, namespaced metadata, version and identity precedence, all export leaves, config and feature order, duplicate and reordered multi-exports, exact legacy diagnostics. Accepted manifests are compared against an independent projection of the request.

Normal operations exercise a synthetic local Workflow callback loop with an inert model, actual compaction of three ordinary messages with a non-default retained-turn count, real ripgrep over one locally created text file (both tool and context provider), and tgrep discovery/empty search. No network, credentials, real model, or other process interaction. The exact UTF-8 JSON-RPC bytes going both ways, exit code, and empty stderr agree in two passes each, 182864 bytes, SHA-256 `2d19b8399d87d0aaddfa70b3f5cbd043ebb5a5d6e2267ae9938649900ed8437c`. Three deliberately broken variants are rejected: skipped version check, skipped ID check, removed short tgrep diagnostics.

The repository's existing tgrep suite exercises real Component v1 subprocess initialization, calls, cancel and timeout with synthetic local workers: 4 tests passed per side; 4 indexed tests skipped per side since the native tgrep binary is absent. No Rust build, GPUI, real tgrep index/daemon, full application test, or latency/RAM claim.

Re-run locally from separate copies of the exact stock and patched `examples/modules` tree (Python 3 with ripgrep available):

```sh
PYTHONDONTWRITEBYTECODE=1 python3 probe.py stock stock.trace
PYTHONDONTWRITEBYTECODE=1 python3 probe.py chosen chosen.trace
cmp stock.trace chosen.trace
PYTHONDONTWRITEBYTECODE=1 python3 stock/examples/modules/tgrep-search/tests.py
PYTHONDONTWRITEBYTECODE=1 python3 chosen/examples/modules/tgrep-search/tests.py
```

## Exact Git proof

`trees.log` lists 13 pairs. `verify.py` applies through an isolated index with `--whitespace=error-all`, runs `git diff --cached --check`, checks candidate before/after stack order and expected changed blobs and file modes, and reverses each series exactly. No patch affects the tested examples slice in these neighbors; the subprocess entry points and helpers are the same bytes for clean and stacked variants. Historical installer #0026 and workflow #0272 postimages already match the clean Core pin; do not reapply them. The compatible earlier stack excludes #0631 and uses the stack-specific #0693 companion after #0682; optional configuration-only fixups stay optional and separate. #0726 is included and has the expected Core `install.sh` owner.

| Core base | Before tree | With patch tree |
|---|---|---|
| Stock | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `533fbaeadddc96acbd28b5618f2be0878949b680` |
| 52 compatible changes through #0726 | `6877ebd4f6b47d5e434d7fec7e13a075813b513f` | `ca23d4fa3ad90ce80b7dfb142a2248d7e031fd64` |
| With optional H/B fixups | `8f3a1995d9215adec9a5875847a400742cde7a24` | `2689c883d2c6767095c98d832a9d6737f15c2db1` |
| With optional H/B/O fixups | `cba3a3736b0d5810079ef06dbe7a52e875a6ff40` | `9efa9a6a809f59be5997bdde1d77e5541748e4c9` |
