# Quota: borrow provider labels until the view owns the final text

**Status: tested at the native projection boundary.** Extensions [`9b9334bd89178befdd56abb57e3757fe5f511477`](https://github.com/Proteus-harness/Proteus-desktop-extensions/commit/9b9334bd89178befdd56abb57e3757fe5f511477), checked against Dot [`fb4dcc71d9b699df6e57fac9481930947acc9809`](https://github.com/Qweasd123tg/proteus-modules-dot/commit/fb4dcc71d9b699df6e57fac9481930947acc9809). Production file `packages/quota/src/describe.rs`, blob `dfb1341421b00a10b3dab58f2a64b4fda7a6ea20` → `541981ec8863d9b2126936761addfd4bb925746a`. `view.rs` is unchanged, blob `91797e1e391b4a8ba58e8c44666ec8a7266ae012`.

Quota badge and detail views consume a provider plan name, balance or one of three built-in credit states immediately. Previously the helper allocated a temporary String even for borrowed text, then the formatter or SDK constructed its own output string. Borrow provider strings and static labels until the output owns them. Non-string JSON values still take the existing serialization path; unchanged behavior for missing values, zero balance, unknown providers, string whitespace and display order. No fetching, quota enforcement, settings, contract or public API changes. Small local win, not a noticeable FPS or steady-state PSS claim.

**Native checks:** direct Rust 1.95.0, edition 2024, `-Dwarnings`, complete exact `describe.rs` and `view.rs` linked to the same warm SDK and serde_json built with original lock (SHA-256 `321ab2dd5866021789c9d825e1e637ef98ad192e7212ddadf01747a22bd234e6`). Stock tests **13/13** both on the exact source and with this patch; **14/14** before and after on the two-file projection stack of #0194, #0295 and the metadata-only-badge candidate. The latter check excludes that candidate's main.rs changes. **288** fixtures of badge lines, numerical remainder, flags and detail nodes matched byte-for-byte in both pairs; frame-less fixture JSONL SHA-256 `00f0f04748e128110a30d845d08ba7eca3be6fb3f13117bae345701ce3c4320d`. One synthetic string of 65,521 bytes per test: payload-sized allocations dropped from **1→0** for the plan badge and balance badge, and **2→1** in the balance detail. The instrumented run validates the resulting full strings and asserts these counts. This is one class of temporary allocation, not a benchmark of the app. No extension binary, live API, system user data or Desktop window used.

Strict forward/reverse apply succeeded with whitespace errors enabled on both source variants. Rustfmt passed on the production file. Patch SHA-256 `9c74bb3f62c5af42adab756b814db262cc4960fd5ce4f8bac4969c3a306fa4c2`; fixture SHA-256 `cb8d468b73b0c39c47da36f4196a3457cdd871467f7893767938a5f4ad053c13`.

Reproduce in a temporary directory with the pinned `describe.rs`, `view.rs` and companion `fixture.rs`. Run the full command once before the patch and once after, with `DEPS` set to the directory of the locked same-toolchain SDK build artifacts:
```sh
SDK=$(find "$DEPS" -maxdepth 1 -name 'libproteus_extension-*.rlib' -print -quit)
JSON=$(find "$DEPS" -maxdepth 1 -name 'libserde_json-*.rlib' -print -quit)
rustc --edition 2024 -Dwarnings --test -L "dependency=$DEPS" --extern "proteus_extension=$SDK" --extern "serde_json=$JSON" fixture.rs -o stock
./stock
rustc --edition 2024 -Dwarnings -L "dependency=$DEPS" --extern "proteus_extension=$SDK" --extern "serde_json=$JSON" fixture.rs -o fixture
# A:
TZ=UTC ./fixture 1,1,2 > before.jsonl
# B:
TZ=UTC ./fixture 0,0,1 > after.jsonl
cmp before.jsonl after.jsonl
```

[Patch](../ready/0384-extensions-quota-borrow-labels.patch) · [fixture.rs](../diagnostics/quota-borrow-labels-fixture.rs).
