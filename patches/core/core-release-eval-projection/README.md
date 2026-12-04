# B93: release unused validated projection before Eval reporting

**Ready**: two changed lines, passive `eval report` only. Core `5f47abc619b0086c0a09ab52d82eb2e65f59977a`, queue `b93start-core.index`.

The report uses the raw journal records after `load_projection()` has returned a **fully validated** projection. Moving just `.records` drops the duplicate final history and unused interrupted/unresolved inventories before accumulating the report. This is the same ownership pattern already in `/analysis`. The strict validation path, validation ordering, typed errors, snapshot read/release, historical scope, report counters and behavior all remain unchanged. No runtime tool actions, approvals, inference, or mutations occur. Only retention lifetime changes, not initial copy/cost.

- `./run.sh`: exact baseline/candidate and exact B33/B55 queue variants of the passive report, real warmed `JournalProjection::build` and Contracts types. Only the storage boundary is an inert already-decoded fixture. Exact CLI report formatting plus error chains: **25 successful and 10 failure pairs across all four sources**, covering empty histories, multiple lengths, unsettled/success/error turns, Unicode, recorded provider counters and inert recorded read-only tool outcomes, reversed timestamps, schema/session/sequence/record/revision failures, mixed-invalid precedence and simulated open/read failures. No agent/tool execution tests. **4 native tests total**, including both existing queue JSON-size-counter tests.
- With 8,192 messages containing 768 text bytes plus fixed multilingual prefix each, signed allocation meter immediately before report accumulation recorded **9,388,042→10 bytes of newly allocated live memory** (raw records already present and excluded from measurement). In 12 interleaved pairs the peak across validation plus reporting still overlapped (14,089,770–14,228,594 B before, 14,100,130–14,199,586 B after). Validation unchanged and dominates total peak; no runtime memory, latency, or whole-process claim.
- `rustfmt --edition=2024 --config skip_children=true --check candidate.rs` passes. `./coapply.sh` passes strict standalone plus identical trees in both orders independently with B33 and B55; exact complete queue `b6723684d9f8` → `c278b3b7f039` via a private index and designated disposable Git objects. No full Core build, live storage/HTTP or publication.


Применение: git am 0001-core-release-eval-projection.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: 2352507e6a1047e73718632fdccf0e02ac0b4e6f
Дерево: 6ff398e38fd68ba746b1038c69273355fbb3b6f0
Компонент комплекта: core
