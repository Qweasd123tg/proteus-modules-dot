# P9 / PR22 — SQLite continuation and cold history

This follows the [original locked Modules check](https://github.com/Qweasd123tg/proteus-modules-dot/tree/34bfbf01a32029cf0dee39f3bc048b650d234779/p9-cutover/pr22-exact-session-storage-pair).
The same actual Modules writer, rebuilt without changing Modules' original
Cargo.lock or SDK, is used in two separate checks:

1. **Latest Core libtest `180f195`:** the existing
   `app_server::session_selection::tests` group passed 15/15. One of those
   tests runs both JSONL and SQLite explicitly: it drops the acknowledgement
   after a real metadata commit, retries the same operation, then opens a
   fresh reader and checks that the original message and selected model were
   preserved. The adapter simulates loss of the reply, not a process kill.
   The previous seven session_reads used the JSONL fixture by default.
2. **Ordinary CLI `be97b2d7`:** four separate Core starts perform one new
   synthetic turn, a cold read through stdio, one continued turn, and a
   second cold read. Output advances from 2 to 4 messages. The SQLite
   journal advances from 16 to 32 rows, the original rows stay byte-identical,
   and both read-only history requests leave all existing rows untouched.
   The session identity stays the same. No JSONL canonical journal is created.
   This is an older tested CLI than the latest libtest in item 1.

The test-only Python probe requires the exact ELF hashes in its opening
checks. It creates its own temporary profile and uses no user data or
external model service:

```sh
python3 sqlite-cold-probe.py \
  --core /path/to/tested/proteus \
  --core-source /path/to/Core/repo/with/be97b2d7 \
  --worker /path/to/tested/proteus-session-storage-module \
  --reference /path/to/test-reference-module
```

This verifies ordinary local restart and durability behavior, not physical
power loss or a published Portable.
