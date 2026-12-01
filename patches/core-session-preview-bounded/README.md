# Core: stop scanning once the live-session preview is full

Core base `1e1c496c7ae067bdcf61ea82ac1e6401d07386eb`.

The server owns the fallback live-session preview. Previously it counted
every scalar, then decoded the first 160 again and built an intermediate string
for the ellipsis. It now finds the byte boundary of the 161st scalar (if any),
copies the prefix and writes the same three dots. Role precedence, trimming,
formatting, and durable summaries from the storage worker do not change.
No change to history materialization or public fields.

Apply with `git apply --check core.patch && git apply core.patch`.
Native: 819 passed, 3 ignored in the Core library suite with the reference and session storage
fixtures. Run `python verify-preview.py OLD_CORE NEW_CORE` with Rust on PATH
to compare the exact two functions on 2,569 synthetic strings. No wall-clock
or memory benchmark.
