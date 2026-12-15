# ARCH191 Core #0928 — use the admitted context provider's identity once

Core current `438d692256c7ba7816752ce707d71127a6ceed73`; exact Dot
`1ca2a75b7f61c867be0c197d6b3d89e74da2323f` through #0922. `candidate.patch`
SHA-256 `2948c9311b2f6e360ad6fbd4babcebcff94053e9e4ca9622c87a3bb2a3e561c7`.

## Ownership

A catalogue entry was `(String, Arc<ProcessContextProvider>)`. Its String
was copied from `ProcessExportConfig::module_id()` before `connect`, but the
client's immutable `target` independently already contained the same
`ProcessExportBinding::module_id`. Both paths used the admitted export ID,
not a worker-returned label. The runtime now owns an Arc slice of the
providers alone. The callback and the add-ons catalogue label consult the
client's one admitted ID. The unused provider field on the crate-local
`ModuleBuildContext` is removed, so unrelated hook, workflow and bootstrap
storage setup no longer pretend to consume provider state. Production
**+12/−22, net −10 lines**; one changed reference in the existing HTTP
lifetime test; overall **+13/−23, net −10**. The new private accessor just
borrows the existing ID; no new representation or public slot.

The catalogue still traverses admitted providers in the original order, stops
on the first constructor error, and matches exact IDs. The lookup still owns
a specific provider Arc across the call. The add-ons reader still detaches a
consumable Vec of individual provider Arcs before any await: after profile
replacement the old registry and unrelated inventory are not held, and the
already-read provider can drop while the next is blocked. An Arc clone of
the whole slice would change this behavior and is intentionally not used.
Configured skills, catalogue validation, callback attribution, cancellation
boundary, process identity and authority remain unchanged.

## Source and Git verification

20 strict apply/reverse trees and both insertion orders. Candidate import or
revert does not change any other file. Exact patch receipts pin the Dot data;
the 86-patch historic Core series excludes #0631. The current pending sample
contains 22 Core changes not already in the current baseline.

| Input | Before | After |
|---|---|---|
| historical stock | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `ee63cf2ed2f87dce8f82abb8daa00fbea6f2ecc6` |
| current stock | `7b87982e7c0ffe4a26130b460ee4e1d23c0de52b` | `eaf725b84a07fa66713dbdb8e08d8a34129cc300` |
| historic +86 | `f0ba1a5b606698a958686c2c181cde17e1f9b09e` | `f1ea4bcdc090dc5242df3b2ea86c2946803f3a9c` |
| current +22 pending | `4651c32834f94b33e1e3666b15cab47145983e07` | `071e3355b83b0d1864513303ebc07600793d47c9` |

`equal-untouched-program.tsv` pins the admitted client target, export binding
and authority, slot admission, all other registry construction, callback body,
skill policy and HTTP test. `fixture-receipts.tsv` pins the full affected
Core adapter and add-ons implementation plus catalogue/bootstrap and
registry excerpts. Current, current+22, and archival stack each use identical
compile fixtures per A or B. No fallback variant or original repo edits.

## Native verification scope

Rust 1.100.1, real SDK and wire DTOs, actual ProcessExportBinding,
ProcessModuleRpcError, admitted target ID accessor, complete affected
context adapter, host RPC decode/encode, and add-ons projection. Exact
catalogue construction and registry/storage field setup are compiled.
Inert process-free transport and profile-generation shell only. The fixture
does not forge/use a broker-owned invocation reference; the actual broker,
process launch, HTTP handler/integration test, config persistence and full
Core were not run. No performance or process-wide RAM claim.

4/4 native tests on each of 8 variants; 3,028 paired byte-exact A/B outcomes.
There are 757 observations per run, 297,149 bytes, normalized trace
SHA-256 `de162293bfa03853ec407b272e9a8fbdf08fe1ab9ad7c9999d7e55b93ffdb8b4`.
Matrix covers no/one/multiple providers, permutations, exact case/spelling,
selection miss, configured provider error, constructor short circuit, real
attribution/typed arguments, failed/absent/disabled/invalid skill catalogues
and barrier-controlled release of old snapshot, unrelated inventory, finished
provider and pending provider. Independent negative controls refuse otherwise
valid callback lookup or return an incorrect catalogue label. Both were caught. The test
transport preserves fixture cancellation behavior but does not prove real
broker cancellation; its production source is unchanged.

No GitHub writes.
