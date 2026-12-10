# Extensions SDK: write the clipboard event without duplicating its text

Production target: [Extensions 9b9334bd](https://github.com/Proteus-harness/Proteus-desktop-extensions/commit/9b9334bd89178befdd56abb57e3757fe5f511477). Exact `sdk/src/host.rs` Git blob `75f46a6466c9b8a179906367f18bf8c5a720739f` → `f1a8cf15693dac440044df8cce925f2dfd62d1e0`. Checked against [Dot 0e54b9b4](https://github.com/Qweasd123tg/proteus-modules-dot/commit/0e54b9b4c718447e229b9ac41b30e311213fe4f3).

`Host::clipboard` receives text by reference, but the old `json!` envelope created a second owned copy before encoding. Serialize a private two-field borrowed envelope through the existing `send_ref` and buffered stdout writer. The event, public method, field order and escaping are unchanged. Clipboard events did not enter the raw `view`/`content_error` causality branch before, and that branch is unchanged. The patch does not access an OS clipboard or alter the client's handling of clipboard requests.

**Checks:** direct Rust 1.95.0 with locked dependency artifacts and SDK sources; **103/103** stock SDK tests in each variant, Rustfmt and strict forward/reverse application. Two real standalone fixture executables used production `Host::clipboard` (not the test interception branch), emitting **10** byte-identical NDJSON lines (**111,376 bytes**), including empty text, paths with Unicode, control escapes, strings around the 8 KiB buffer and an 80,000-byte payload. Three closed-pipe executions per variant all returned the ordinary success status without panic; the stock writer tests also covered partial writes and serialization failure. The allocation oracle's after-mode failed on the baseline as intended.

The instrumented call for a short file path took **7 → 1** allocations/reallocations on this runner; one buffered writer allocation remains. The large synthetic payload required **1 → 0** allocations of payload size or larger. Counts cover the call only, not construction of the input string. These are local measurements, not whole-app memory/FPS claims. The fixture only writes synthetic path/text frames to stdout; no Desktop, user data, actual clipboard, public network or Cargo rebuild.

**Reproduce:** use before/after full `sdk/src` copies in the fixture directory, with this patch in `after`. Set `DEPS` to same-toolchain artifacts built with locked dependencies (original `Cargo.lock` SHA-256 `321ab2dd5866021789c9d825e1e637ef98ad192e7212ddadf01747a22bd234e6`). Run `DEPS=... bash run-probe.sh`, then `python3 verify-pipe.py`. The pristine binary called with argument `after` is the negative allocation control.

- Patch SHA-256: `32809e11fa9158720535a9e7f17cd54c34e21423f57bbc7497c0bbad99e06807`
- Fixture SHA-256: `09c834547a05f74b13ce796b915e3072e1751b9e209b176b37c5621b1b5545d4`
- Build/probe script SHA-256: `bc43e0a79eeafa0e9b3262f79992f5e28ab7b0907df3690ad5de747d6ea79f71`
- Pipe verification SHA-256: `c78a1ee9d7972c863cefef68a4b23363771701297699ee45e5eec9f5c34481d4`
- Captured NDJSON SHA-256: `242882e1d34b67b7df9ead5784ff5be66fcf77bb2de8c58eb7b54d9aa880f36b`

[Воспроизведение](../diagnostics/wave106-sdk-clipboard/run-probe.sh) · [Проверка закрытого канала](../diagnostics/wave106-sdk-clipboard/verify-pipe.py).
