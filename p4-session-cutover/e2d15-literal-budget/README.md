# P4 / E2d15: Check append capacity before retaining progress

The private receiver already limits a full prefix by number of turns and by
the sum of literal terminal bytes. Enforce those same limits before publishing
a pending successor. Use the exact byte count observed inside the existing
RecordStore Finish transaction, not a caller's estimate. Reuse accounting from
the existing projection; don't scan or read the stored prefix again.

The same private check can reserve space before starting a bounded turn, but
this does not change ordinary chat admission or route any writer through the
new store. It budgets the next retained row, not the decoded history, final
response envelope, RSS, or future user-visible page sizes. No on-disk format,
stock default, public endpoint or permissions change.

Production patch 0001: Modules `6af8b7a611052ca46fb39a07db38f3290807e3e9`
to `d0200414e6c4b310b3fa7a2b64bbff3b0958e4f6`. Optional test patch 0002
goes on top of the E2d13 and E2d14 witness patches plus 0001, producing
`a02bae240eedd62227e6cbe95207f656df14d5ce`.

The actual non-test library and the optional test binary built. Six focused
tests passed: exact boundary arithmetic, both extended three-turn donor
fixtures, and three earlier regressions. In the fixtures the count supplied to
the check is independently matched to the bytes actually sealed in Finish.
The arithmetic test includes the full count and aggregate limit; no physical
over-limit append and no ordinary Desktop cutover were run.
