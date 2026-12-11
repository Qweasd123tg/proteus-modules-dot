# W273 · Context: retain the usage window, not a whole catalog per chat

Base Extensions 71eb9807fb749508747f69b13ad947db4edf323d; Dot inventory aa114b9dc001f5ac855018f5fd75a5a17d30e148. Patch applies to the Extensions repository. No upstream or public ABI changes.

The standard Context extension is a native process. It requests session state, not transcript entries. The SDK parks its per-session state between windows. Before this change Context kept the entire decoded state (including the model catalog, session settings, tools and execution state) after displaying each session, although the package's only reads use the nested context field for its badge and popup request hint. The patch trims that local object during render. Absent state vs null state, absent usage vs null usage and unknown fields inside usage survive. The popup still fetches its authoritative result over HTTP. No other package, host, SDK default, permissions, manifest, view settings, or frontend changed.

## Reproduction

- Compare two ordinary extension-context debug executables built with cargo +1.95.0 build -p extension-context --locked --offline -j1. Synthetic baseline/candidate AB–BA–AB ordered pairs for each fixture; all numbers are medians of three fresh processes. probe.py uses the shipped tests/wire.py plus the locally built before.exe and after.exe. No live accounts or model requests.
- Give the process one independent selected session per mounted window. Each gets a full real-protocol snapshot, including 24 registered synthetic tools and the chosen number of catalog rows; empty transcript. Sample Linux smaps_rollup 60 ms after all badges respond. The fixture's compact encoded states are 12,590 or 104,154 bytes each. Full states are parsed/transmitted both ways: this changes how long they remain resident, not the ingress volume/peak.
- Then send a distinct usage update for each session in reverse order, check updated percentages, render settings page and preview, fetch popup from local HTTP fixture, close/rebind a badge from one session to another, close and reopen. Per matched pair, the inspected JSON response frames are identical (8 frames for one window, 18 per six-window run). There is still no guarantee that state with no rendered surface is trimmed; the patch applies at render, not on receive.

| Chat windows × model options | Extension PSS before → after, KiB | Pss_Anon before → after, KiB |
|---|---:|---:|
| 1 × 32 | 3235 → 3219 | 512 → 512 |
| 6 × 32 | 3771 → 3271 | 1048 → 540 |
| 6 × 400 | 7709 → 4026 | 4976 → 1296 |

SwapPss was zero throughout. No demonstrated material single-window improvement; long-lived savings are measurable with multiple independent sessions. This is PSS of one native extension process, not entire Desktop, a renderer benchmark, wire savings or a claim about peak RAM. Test via cargo +1.95.0 test -p extension-context --locked --offline (12 passed), then cargo +1.95.0 test -p proteus-extension --lib --locked --offline (112 unchanged SDK tests passed, including exact nested full-state ownership and scope restoration). git apply --check --whitespace=error-all succeeds.
