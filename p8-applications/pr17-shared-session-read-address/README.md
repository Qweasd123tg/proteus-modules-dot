# P8 / PR17 — one session address resolver for seven HTTP reads

Start from the [verified Core source replay](https://github.com/Qweasd123tg/proteus-modules-dot/tree/25e35e79b119f4adb7b7bf3cb9d39f08c6b039ab/verification/core-source-replay-2026-12-07/)
and apply this patch after the two replay patches (not in addition to a second copy of the base series).

| Item | Identity |
| --- | --- |
| Base Core tree | `be97b2d7444449c40cf0aee8de2aaa33bad0b887` |
| Result Core tree | `8271e6da61c413bea6e78b948480b524de7928eb` |
| Patch SHA-256 | `5a801f0d0f7998d3ede0e5ddae3fc2ecfa9b023ae3e5887b3a47e4b95ed50d4b` |

History, context, conversation, usage, history pages, history turns and latest
tool state use the same local address resolver. It still parses the required
address, canonicalizes it and resolves it through the same state in that order.
The existing cold/live branches and endpoint-specific query validation are
unchanged. Cached-tail intentionally keeps its lighter path; /analysis keeps its
different error order. One file, 20 lines fewer. No protocol, permission,
on-disk, I/O count, performance or default changes.

The native evidence is scoped to the built Core libtest, using local reference
and JSONL storage fixtures; no GUI, real model call, live data or whole
Portable. See `native.json` for exact suite counts, dependency identities and
build measurements. In an already prepared stand, use
`cargo test --offline --locked --jobs 1 -p proteus-core --lib --no-run`, then run
that libtest binary with either the suite filters or the selected names from
the receipt, `--test-threads=1`, and the indicated reference/storage binaries via
`PROTEUS_TEST_REFERENCE_MODULE` and `PROTEUS_TEST_SESSION_STORAGE_MODULE`.
