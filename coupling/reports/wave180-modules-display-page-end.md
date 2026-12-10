# End a full display page at the last visible record

Modules `88752e1cf65040e5c4753a39fc2e8d2ee151ebba`; Modules' pinned Core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`; reviewed Dot `cb9e8d6d89978298bafb60a8877a8a09f1d8cd74`.

Display snapshots contain only selected journal records. When a page filled its row limit exactly and later canonical records were all hidden, the previous response advertised another cursor. Core dutifully requested one more page; that page was empty. Recording the sequence of the last fully written visible row lets the full page return no continuation. No lookahead read, extra scan, or retained list of keys. Actual record data, canonical paging, stage byte limits, and source-version/integrity checks before and after page access are unchanged. Directly asking for a page at the end is still valid. Only this display cursor changes; Core already accepts a terminal display page before the end of the canonical journal.

One extra u64 in the private writer and in the finished stage (8 bytes each in this build); no wire/persisted field. The production patch also adds an assertion to an existing JSONL/SQLite contract test, no new permanent test suite. That full integration test was **not** run here.

## Targeted native verification

Rust 1.95; exact production stage writer/reader, exact Core `scan_from` loop and snapshot/page DTOs; temporary real files; inert message/record variant stand-ins and an in-process transport. Dependencies checked against Modules Cargo.lock. No real IPC requests, GUI, full storage build or latency timings.

- Core scan, stock → patched, with 64 visible rows and one later hidden record: **2 → 1 storage requests**. With 128 visible + 7 hidden: **3 → 2**. With 192 visible + 19 hidden: **4 → 3**. For 63 visible + 1 hidden, 64 visible + no hidden, and 65 visible + 1 hidden the count stayed **1, 1, 2** respectively. Returned sequences matched exactly.
- 2,304 combinations of visible rows, cursor positions/rewinds and page limits checked against an independent expected sequence; includes no rows, a forward jump and backwards seeks. Multi-MiB byte-budget lookahead and same-turn checkpoint suffixes remained ordered; an out-of-range cursor, truncated staging file and a failed budgeted write still failed.
- Five tests per arm: stock 5/5, patched 5/5, stock + #0622 5/5, both together 5/5. Applies forward/reverse both standalone and on #0622; rustfmt verified. The reduction is one terminal request only under the stated condition, not one request on every page or a general startup speedup.
