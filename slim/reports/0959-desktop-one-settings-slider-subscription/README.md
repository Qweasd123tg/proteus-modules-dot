# ARCH196 · One owner for settings slider subscriptions

Settings had two nearly identical ways to subscribe to a slider, convert its
value, update preferences, and redraw. A single private subscriber now owns
these steps, with the commit timing explicit at each of the six registrations.
**10 production lines and 276 source bytes removed** (+15/−25), no public API
change or added test burden in the application.

Interface-text size and settings width still preview without writing on Change
and commit on Release. The four other controls still write on both events.
Every event still notifies once, after the write where there is one. All six
preference fields remain separate, and no change to ranges, rounding, reset,
synchronization, layout, or readout is included.

## Source and exact rollback

| Route | Before tree | After tree |
|---|---|---|
| Current `584a72fd5e955e40582f36ab64ba06b1f34be484` | `414c38af7f9c92fd840ee097025109b4b7b7e8f1` | `829751cbdb1e2c05a05ac05ec4d1f412b6eecd27` |
| Clean historical `8814d334d39484e34da734d324d1e34ff415cc53` | `b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64` | `7c08ddbcb628b4463d82b64a2566948d48ebcc9f` |
| Historical archive through #0953, Dot `a9a9084c6ce7f9e2849f3867d4b8834ece356fe6` | `8d8633fed534c4847214c7bae2dc372b7015e9b7` | `0a8a0ffeaa0996ee4d9f53ab27e50ee7d6344f09` |

One patch, SHA-256
`12c509db7da7a95f4c55841bc1399364d0903d630115cb7e3fc82b64e859411d`.
Strict forward/reverse on all three, plus all 121 historical patches reversed
to historical stock. Focused rustfmt passed on all six source variants. The existing GPUI drag test uses the renamed shared subscription (+1/−1); its assertions are unchanged. Exact
comparison after excluding the subscriber and registration code confirms the
rest of the file stays byte-identical per pair.

## Runtime evidence and limits

Rust 1.100.1 compiled the literal subscriber and six registration callbacks
from both sides, with the exact vendor `SliderEvent`, `SliderValue`, and
`SliderValue::end`. GPUI subscriptions and preference writes were recorded
by typed fixture sinks. All **468 observations per side** matched both the
explicit field/write-order assertions and the other side's trace SHA-256
`95d74cd64d932e1d869fa0229ab690382b07c53f18bb2539bd3c2b1fd8d6a267`.
They cover six controls, 13 end values (including numeric edge cases), six
Change/Release and Single/Range combinations per value, subscription identity,
edited field, rounding, and write-before-notify order. Current, clean, and
historical stack produce a byte-identical fixture for each corresponding side,
so only two binaries were run. No native GUI/GPUI drag, disk persistence,
Cargo workspace, latency, or memory claim.

To reproduce, run `make.py <sizes.rs> <variant-directory> <vendor-slider.rs>`
for baseline (`new`) and candidate (`latest`), then
`run.sh <fixture-directory>` with `PROTEUS_RUST_ENV` set if needed.
