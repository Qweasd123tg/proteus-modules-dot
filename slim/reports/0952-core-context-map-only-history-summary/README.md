# ARCH195 / #0952 — pass only the history summary to the context-map owner

Core main `8228ee1cfdbc733af0ed0afd9180aa4400d1eaf1`; historical stock
`ef797c48ce4b10e39b821d90f50b45593b26ff4d`; exact compatible archive pinned
to Dot `ad410f1220ad31d918e389c0051131dab04fe18b` through #0946.
One ready patch candidate, no original working-tree/index/ref/remote writes.

## Removed adapter

The context map always consumes an `AppContextHistorySummary`. Its private
`HistorySource` enum duplicated the presentation input shape by allowing a
full canonical history to flow through the generic context-map assembly.
Stored reads already own a ready summary. The live fallback now computes the
same summary at its existing blocking boundary, drops its temporary raw row vector at that point,
and hands only the summary to presentation. The context map can no longer
accept or accidentally retain a full message list.

A present cached summary, including a zero-row summary, never requests
the fallback. Provisional views still return before reading either
history or the event log. The fallback still requests history before
the log, still invokes the same summarizer once on a blocking thread,
and drops rows before the same telemetry read. Existing path authority,
session identity, warning/error ordering, telemetry-cache retention and DTO
are unchanged. Production +26/−30 (−4); tests +7/−6 (total −3).
No changes to storage/history transport, validation or writer behavior;
no standalone timing, memory, or whole-project improvement claim.

## Exact application and reversal

`python3 -B verify.py` pins predecessor bytes to Dot, uses a private transient
index/object directory, and proves both candidate orders and strict reversal
on 22 exact trees. Historical #0934 after #0928 uses its explicit compatible
predecessor; #0631 is not applied. Core context DTO and event source are identical at checked
pins. `equal-untouched-program.tsv` hashes the provisional phase, stored read
decision, usage path, actual history summarizer, telemetry parser and cache
that remain unmodified. `fixture-receipts.tsv` records the compiled source
extractions.

| Tree | Before | After |
|---|---|---|
| Current stock | `a7a5666e3b76a7c193f1140d9cf40b16f4c5227c` | `882f0a4c9c0bfbb597cc72c1bbef1e1f43d9acdb` |
| Current + 26 pending Core changes | `518aab4cf9c0c80a649c51f56395f01311be4542` | `6fe344bfd4d120bb4b18c7a8502f09107bd73981` |
| Historical stock | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `745539ba9245592d245dd1c8b70ebfc63b6a8bf5` |
| Historical + 90 compatible Core changes | `da0d7382a4ee575bd9984153fd9e31995cb8d032` | `3b3d73f1216e6ad47ffc03ca20f06222db6c1510` |

## Focused native verification

```sh
bash run.sh current-before current-after \
  historical-stock-before historical-stock-after negative-live-adapter negative-disk-order
```

`python3 -B check-fixture-groups.py` independently checks that archive,
current and current-with-pending extract byte-identical fixture source on
each side. The historical stock telemetry differs in unchanged code, so
has its own compiled pair. The command builds only the four unique
fixtures, plus controls, instead of spending shared linker space on duplicates.

The fixture compiles actual `AppServerHandle::context_map_snapshot`, complete
`context_map`, context summary logic, JSON size writer, telemetry parser/cache
and shipped unit tests. Ordinary temporary event logs exercise real I/O
and UUID scoping. Tokio worker thread identity is checked so accidental
blocking on the caller cannot pass. Runtime/SessionStore/workspace-guard
and configured event-log source selection are inert fakes; no real providers,
processes, HTTP, GUI, full build or storage-service integration.

**Verified:** 8/8 tests on all four unique native source variants. Each
run emitted 180 observations (144 live + 36 stored) and a byte-identical
76,654-byte trace, SHA-256
`6201ffce6836bcafc87fb115f5bdb7d3f7a58d345adba0a9118f42522fb6cae4`.
That is 360 paired observations counting both genuinely distinct source
pairs; the archive-and-current fixture aliases add Git evidence, not new
scenario counts. Fast summaries with no rows, fallback summary on the
blocking thread, provisional no-read views, actual telemetry log scope,
and source/telemetry error precedence are covered. Both controls were
caught: unconditional live history read and accidental discard of the
caller-owned summary. The native log contains one authoritative pass
per variant (no implied additional repetitions). Temporary compiler
outputs were released before the next lane.
