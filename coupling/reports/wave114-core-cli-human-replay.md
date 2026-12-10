# W114 — write the CLI human replay report directly

Exact Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b` (tree
`0de6d898279f6699b67db599c2fe49f5099446b2`), checked against Dot
`bf4a54ee3a6d11a53ac124d59714c0721d1f44ce`. The existing eval report
has a similar direct-write pattern; no existing patch for the human
prompt report was found.

This changes only **formatting** of the existing CLI prompt replay report,
not Workflow Replay, replay execution, provider calls, permissions or
operation choices. The formatter used to hold owned lines (including a
full copy of the replay text) and join them into a second buffer. Now it
writes to the final string and reserves once before appending the large
response text directly. Minor values such as usage labels may still own
small strings. The JSON mode uses the original serializer unchanged.

## Exact parity and allocation witness

`extract.py` extracts the actual old and new human formatters. `measure.rs`
uses the typed Core report with local synthetic values. **192/192** complete
report comparisons were byte-for-byte identical (missing IDs, Unicode,
CRLF, NUL, empty vs whitespace-only text, omitted vs present diagnostics,
both flags and name groups); no replay was run.

| Replay payload bytes | Alloc/realloc | Requested bytes | Additional live peak bytes |
|---:|---:|---:|---:|
| 0 | 49 → 7 | 2,512 → 1,777 | 1,785 → 1,023 |
| 21 | 52 → 7 | 3,396 → 1,777 | 2,261 → 1,023 |
| 1,050 | 52 → 8 | 5,454 → 3,461 | 4,319 → 1,684 |
| 1,344,000 | 52 → 8 | 2,691,354 → 1,346,411 | 2,690,219 → 1,344,634 |

The allocator window excludes the already built input and expected text,
and reports only Rust allocations within the extracted formatter, not
real CLI execution time or PSS. See `measure.log`.

## Exact native checks and tree

Rust 1.95.0 `cargo +1.95.0 test --frozen -j2 -p proteus-core --bin proteus
--no-run --message-format=json`; exact checkout manifest and
`fresh=false` confirmed. **3/3 native**: two report checks (human golden,
CRLF/Unicode large response and JSON schema, plus eval report) and strict
CLI argument parsing. No provider, storage, or module tooling was run.
Native ELF SHA-256:
`c75e695b7d1324900cc8c538655fe68e66d9fc402bc7fb3bf6e24f5238c9ae8b`.
Logs `FINAL.tests.log`, `FINAL.command.log`.

Patch SHA-256:
`656d496955b7ce428a0f5c5843e9529340791acc68eac1d29a57ff14b384a6a2`.
Verified exact forward/reverse; candidate tree
`e44e9a94bd7b342a7793d665d5189524b6c9c738`. Only the CLI formatter and
its unit test changed.

[Замер форматтера](../diagnostics/wave114-cli-human-replay/measure.rs).
