# W111 — no history index for empty or single context estimates

Base Core: `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b` (tree
`0de6d898279f6699b67db599c2fe49f5099446b2`). Prior work compared against
Dot `16f4c7d1d309ce5a26ef3fba1cf19abb16284a09`. Dot #0374 defers parsing
opaque estimates in Modules; it does not change this contracts helper.

When the coding workflow prepares the next model request it filters optional
accounting hints against the retained opaque part IDs. Until now even one hint
required a temporary HashSet of **all** opaque IDs. For zero hints the helper
now does no scan; for one, it scans the borrowed IDs once, stops at the match,
and uses no allocation. The several-hint path remains exactly the old index
and stable retain. This is an advisory accounting projection, not material
or prompt policy: no change to IDs, checkpoint payloads, invocation, context
selection, providers, trust, wire schema or metadata handling.

The production Modules workflow already skips the zero-hint call; the
single-hint change is the applicable optimization for that workflow. No
performance claim for ordinary text-only requests or multi-hint requests.

## Native A/B and forward/reverse

Rust 1.95.0, `cargo +1.95.0 test --frozen -j2 -p proteus-contracts --lib --no-run
--message-format=json`; compiler JSON confirmed a newly built ELF from this
checkout for both A/B versions. Baseline SHA-256
`76668b73a920a1a37473b56a96a9b02194e910f70ec7ce9f9c1c7ae6f2d4a24a`,
candidate SHA-256 `461803085835dd7f5a8b51b03e870835de0153f55547da6809b7b9fd37f8210c`.

The same test observer first ran on the unmodified function: all retained
values and identity assertions agreed, but the added allocation assertion
failed. Each zero/one-hint scenario allocated or reallocated **13 times**
and requested **557,196 bytes** on a fixture with exactly 10,000 distinct
opaque parts. The candidate produced the same retained hints with **0 calls /
0 bytes** in each case. Scenarios include empty, first matching entry, last
matching entry, a matching ID on a text part only, and missing ID. The same
test also checks stable order and duplicate handling in the unchanged
multi-hint branch. These numbers are Rust allocations in one synthetic
function call, not PSS or wall-clock measurements. Logs:
`BASELINE.tests.log`, `FINAL.tests.log`, `FINAL.adjacent.log`.

14/14 exact native checks: input-estimate tests 5, canonical-request 2,
context construction 1, context-preparation contracts 6. No full workflow
worker, live provider, sessions, application bench or network used.

Patch SHA-256 `117045cc19b2454f347304845548aaa76d78f4d9836dd07dc26b2f38e3cdc161`.
Fresh temporary index produces tree `7bb1b647fe2ced60570fe26743ad308fb66e841c`,
then reverse restores the base tree byte-for-byte; diff is two contracts files.
