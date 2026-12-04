# B68 Core: keep the owned bounded text of a live tool card

Owner: Proteus Core `5f47abc619b0086c0a09ab52d82eb2e65f59977a`, one file:
`crates/proteus-core/src/app_server/turn_progress.rs`. Patch: `candidate.patch`.

The existing structured tool result formatter already bounds the output to
10,000 UTF-8 bytes without splitting a scalar. It returns an owned String, but
the sole card updater immediately borrowed and copied that text. Carry the
existing Cow into the updater and move its owned prefix, trimming the
formatter's spare capacity. That capacity trim can realloc (and potentially
move memory); the patch does not promise fewer allocator requests or no copy
inside the allocator. Direct error/output text keeps the identical borrowed,
bounded copy. Raw events and formatting, statuses, fields, metadata handling,
exact thread/call owner, and on-wire schemas are untouched. No tool execution,
admission, permission or endpoint implementation changes.

`run.sh` builds exact before/after TurnProgress, text helper and existing tests
against the pinned warmed Contracts and Rust libraries. New fixtures use
in-memory events only; they never execute named tools or subagents. 40 tests
pass (19 existing cases each side and two new differential tests). 864 paired
snapshot bytes, string boundaries and retained capacities: root, ordinary
nested, background nested, duplicated call ids between threads, direct
error/output, no-output status, JSON, text, media labels, multipart, many
Unicode boundary lengths, terminal metadata, bad and oversized metadata.
The differential also asserts the emitted text equals the exact byte-prefixed
full ToolResult rendering, and the size of the retained string equals its
capacity.

Isolated allocator meter around one event update, excluding the result
envelope, snapshot and JSON serialization:

| Synthetic result | Old → new peak requested live bytes above entry |
|---|---:|
| Long structured JSON or mixed JSON/text, 10,000-byte card | 26,381 → 16,481 |
| Long structured text, 10,000-byte card | 26,381 → 16,388 |
| 1 KiB structured JSON | 3,106 → 2,052 |
| Long direct error/output | identical |

All measured allocation request counts and gross request bytes stayed equal,
as did retained data. The peak from simultaneously owning the prefix buffer
and the copied card string fell. These are scoped requested bytes, not a
measurement of transient realloc internals or whole-process RSS/PSS. No
full Core, GPU/window, HTTP integration, or Portable runs.

`coapply.sh` verifies stock and both orders with B36/#1507 and separately
B65. The whole B68 queue goes from f99378421222bb09074118cbd177d1b9f8e3f8a2
to c5b54f1e60215c231a28764dddd8516da9e1161b. No queue or upstream modification/
publication; the ~2.43 MiB proof executable was removed after running.

Применение: git am 0001-core-move-bounded-live-tool-preview.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: 22c78ead50f9d721b719e7cff20abcf6e84156df
Дерево: c2ef40abfdbaaa9f4f5d6738c94156faff0a79ac
