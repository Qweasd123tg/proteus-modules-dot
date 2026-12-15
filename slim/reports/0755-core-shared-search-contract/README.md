# ARCH161 · Core examples: one literal prefix and search reply contract

Core `ef797c48ce4b10e39b821d90f50b45593b26ff4d`, Dot `3802130ad0a20b76ac2525aa1e7c18c7aa090ebd`. Candidate only; no write to original checkout or remote.

The ripgrep and tgrep Python examples each owned the same leading `./` normalization and the same formatted `ToolResult` payload. Move those primitives to the small, example-only `search_contract.py`, not to component transport or Rust Core. The primitive scans leading pairs by offset and slices once; both callers use their existing locations and policies. Ripgrep's context-provider output remains the structured chunk list (it does not pass through the tool renderer), and tgrep retains its own freshness and limit metadata, lazy prefix cache, and engine selection. Changes: **+28/−21** source lines including the shared helper. The result contract, search/filter/limit/cancellation order, profiles, events, and authorization rules did not change. Copying the examples independently requires the new adjacent helper as well as the existing component-runtime helper; no repository copy list for these examples was found.

## Proof

`probe.py` drives the actual example entry points over Component v1 stdio in a temporary directory, with actual ripgrep and a local scripted tgrep child that emits controlled rows and records its args. Compare four trees: clean, clean + candidate, full #0747 stack, full stack + candidate.

Per variant: 105 independent prefix cases; 50 rg tool calls and 50 rg context-provider calls; 100 tgrep tool calls in indexed/current modes; 54 isolated scripted tgrep subprocesses actually launched. Includes multiple repeated prefixes, literal prefix/suffix rules, empty/absent searches, zero/positive limits, Unicode and colon-containing paths, output whitespace and current/indexed flags. The independent oracle checks structured chunks and exact rendered metadata; complete wire hashes below agree (temporary fixture root tokens normalized, otherwise original bytes). Mutations that trim only one prefix or stop stripping formatted text both fail.

- Lexical cases: `7933be73feb9c1e4e23e8982018f04dfd4226194164f8b5c6094f280f7f7d3b2`.
- Actual ripgrep worker traffic: `7aec533f552acdf34e8ae27d2c7d6026feb565d6d89e508f065714b27b22fe4d`.
- tgrep-worker traffic with fake child: `3e8cda3417f9af6156ab0a7d3d57cd9162aa25333f63fc4d0f06b8f525ac24f4`.
- Scripted backend argument trace: `5e4351da166080d6ea3163f8cb66218b431556995f3f5a5ae99c8874cc50bdbe`.

The repository tgrep suite passes all four available protocol tests per variant (including cancel and timeout); four real-index tests per variant are skipped without the tgrep binary. `prefix_slices.py` counts the exercised slice operation on an instrumented 256-pair path: **256 → 1** in each example, same resulting string. Counts are not native heap or full-app measurements. No real tgrep index/daemon, integrated Rust/GUI or performance benchmark was run. No external services, models, or private files accessed.

```sh
for variant in stock chosen stack-stock stack-chosen; do
    python3 -B probe.py "$variant"
    python3 -B prefix_slices.py "$variant"
    python3 -B "$variant/examples/modules/tgrep-search/tests.py"
done
```

## Exact Git proof

`verify.py` pins every predecessor patch to the Dot SHA, applies via a temporary isolated index, checks both candidate orders, exact apply/reverse trees, whitespace and changed paths. Tested source modes/bytes in the exact stock/current stack are verified, with optional H/B/O neighbors separately. The explicit 56-change stack includes #0726, #0729, #0735, #0741 and #0747 and uses the #0682-compatible #0693 companion; #0631 excluded. Seventeen verified pairs in `trees.log`.

| Core state | Before tree | With candidate |
|---|---|---|
| Stock | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `ca11cea64bfa17d90b36724e11c048a5cea7e265` |
| Full #0747 stack | `52b2abbc73db620d926e2a80cc216036faf0d041` | `3b90abf6229db32ce3f11f2f3dfa77f6debb0ea4` |
| With optional H/B | `6f7b6c5eaf8d47494b85505872e338c2527a03be` | `c4982b9d7b46dcca46251c839bd4b72439ae3fba` |
| With optional H/B/O | `7cc06083ac387006175ec10c797dcd2d88b49298` | `a30218c718e49166df27a99307548637b82a12a0` |

Disk budget: before the tests, verified and reclaimed 1,499,136 allocated bytes of my regenerable prior duplicate trace copies, detached per-wave indexes and diagnostic drafts. Canonical traces and final proofs remain; `regenerable-cleanup.json` records hashes/recreation routes. This wave uses less than 0.5 MiB persisted, plus the disposable index in /tmp. Net scratch change from my work is negative. Neither another lane's artifacts nor any user-owned content were removed.
