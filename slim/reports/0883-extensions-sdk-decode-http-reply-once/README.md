# Extensions SDK: one JSON reply decoder

The duplicate private five-argument `request` forwarding layer is gone. The public active-session GET delegates to the existing explicitly addressed GET, and default POST delegates to the existing timed POST with the same 15-second constant. JSON consumers (direct and prepared requests) call one private decoder after the same transport; `api_text` still bypasses JSON decoding. No public method/signature, transport policy, query/JSON field order, address, timeout, authentication, local ownership, HTTP error precedence or feature negotiation changed. Error replies are still handled by the transport before choosing whether to decode a successful body. **+11/−18 production lines**, no test-source changes in the patch. No whole-app RAM or time claim.

## Exact application

One patch on the two exact trees. Both whitespace-strict forward and reverse and the tracked working trees were verified.

| Source | Before | After |
|---|---|---|
| Latest Extensions `cb20fdc002bda77c44e9e1041b15c18b7e4bd4f5` | `7914ffb417a3af972b70388800ad880877285366` | `1b3bdf8a7141effa4b66126e0620030494440642` |
| Historical `a9a1b478530104319ee2ade4dd09c912d23bab68` + 76 applicable Extensions patches from Dot `28551b2011e79615255324650a44be8459c90286` (through #0877 with its archive-only variant in place of its main variant) | `d9c3fb9c1034b829c2c10a84195eb3be295e13fb` | `0908bc3454aff0a47f6554faf2469980d981e8e3` |

Patch SHA-256 `dd9737a7942f76bfec439cf275b9deb25dba927b41ef9e0207f1f9819b0299fc`. The bare historical checkout was not tested; the full historical series retains the existing common request preparation from #0593.

## Evidence

- Rust 1.100.1 formatting and offline locked SDK library tests: **524/524**, 131 on each of four variants. Native Plan and Quota workers were freshly built against each matching SDK.
- [Native caller](http-reply-oracle.rs) + [loopback oracle](http-reply-wire.py): **eight runs** (two on each variant), each with **19 results / 1,026 bytes** and **17 exact request records**. Response digest `64b1a4fe96633ebc2430c4e1e16278d88237551c28a1466c36bea97c19c1ebfc`; request digest `d89307e5466466a2b0337b4a1bc5aba16436532734dd857a25716d810d8be3f5`. Success JSON/scalars/null, raw UTF-8 and empty reply, invalid JSON and raw bypass, active/explicit/global addressing, duplicate query keys, default/explicit timed mock POST, typed 409 and plain 503, inspector header, and a prepared GET that still uses the captured session after the original Host is dropped. Asserted bearer/header/body and exact order. Successful timed dispatch exercised; wall-clock timeout not benchmarked.
- The real Plan worker also repeated the published [#0871 raw frame probe](../0871-extensions-plan-drop-popup-render-callback/popup-wire.py): 10 selected frames (6,040 bytes, SHA-256 `8363c5351d7e5fa7747d0312828a74ad88d7b92dbbceccedaf7c1223e24f2f73`) and six read-only GET records exact in all eight runs. All eight stock Plan+Quota transport smokes passed their assertions. The complete stock traces contain incidental async emissions (the same latest ELF can yield 100 or 103 frames before and after); whole stream byte equality is not claimed.
- No whole GUI, real backend, or external HTTP request was used. POSTs went only to a local no-op fixture.

For independent reproduction from each verified baseline, then again with the patch, expose the test caller only as an untracked SDK example:

```sh
cargo fmt --check -p proteus-extension
cargo test --locked --offline -p proteus-extension --lib
mkdir -p sdk/examples
# Do not overwrite any existing example.
test ! -e sdk/examples/http-reply-oracle.rs
cp /path/to/http-reply-oracle.rs sdk/examples/http-reply-oracle.rs
cargo build --locked --offline -p proteus-extension --example http-reply-oracle
python3 -B /path/to/http-reply-wire.py "${CARGO_TARGET_DIR:-target}/debug/examples/http-reply-oracle"
rm sdk/examples/http-reply-oracle.rs
```
