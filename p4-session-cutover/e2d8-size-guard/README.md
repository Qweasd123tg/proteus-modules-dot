# P4 / E2d8: Refuse oversized snapshots while the original chat still owns its history

The isolated offline cutover now measures reply size after confirming
the exact prepared source and before staging a new receiver or writing a
new owner. The budget uses the current 4 MiB private reply limit and the
canonical terminal's 1 MiB body limit. It bounds both typed JSON and the
transport's JSON value form: a stored `f32` score, for example, can occupy
more bytes after conversion to a value. The original chat can be valid
in normal storage even when the private migration cannot represent it.

The reply's fixed fields are measured using the actual typed envelopes.
For a nonempty history, a first append adds at most the bounded
terminal's message array minus the two brackets plus one delimiter.
Only the known revision and last-turn fields grow outside that array.
An empty history still has its bounded genesis-only path. The check can
conservatively refuse a session that would fit with a small first turn;
it does not silently start a partial migration or raise either limit.

Apply 0001 on Modules E2d6 production
`9278ffe84de9387a8a27a982640af01d266e8516` to reach
`68254b529a662aef041c2af7834d2086a13446e5`. Keep the matching E2d6
Core private wire dependencies. The normal storage path, installed app,
Desktop, and writable continuation are unchanged. This guard prevents
an unsupported conversion on the isolated path; it is not streaming or
a large-history memory optimization.

Optional 0002 combines the preceding native storage witness with
the synthetic cutoff checks, yielding
`fccf89de7d86872230d479a54ca68398c0c37894`. Do not apply the
preceding witness separately. Built the exact non-test library
and test executable. Four focused tests passed. For both JSONL
and SQLite, a 3,553,728-byte full genesis reply fit the original
cap but lacked space for the bounded first append. Transfer was
refused before any receiver was staged. Control and journal
bytes stayed unchanged; reopening through normal storage and
acquiring its ordinary writer returned the same locator,
generation, revision and all 54 messages. The previous smaller
canonical append still reopened correctly.
