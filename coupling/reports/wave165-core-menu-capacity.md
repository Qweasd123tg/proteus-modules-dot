# Core: allocate the final choice table once in two configuration menus

Base `Proteus-harness/Proteus-core@7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`; deduped on `Qweasd123tg/proteus-modules-dot@cd65afe2a8216d113459f8268cffe34db0b122f3`. Prior #0496 extracted the behavior formatter from the live lock; that change is present in the pinned baseline. This patch only sizes the output of the existing formatters.

Both the behavior-mode picker and reasoning-effort picker create a mandatory default choice and append a known number of choices. Creating a one-row vec and then extending it requires a reallocation and may leave unused rows of capacity on small menus. Pre-size each vector to the known length. No new helper, ABI, config handling or permission/mutation logic: ordering, labels, fallback values, and suppression of unavailable controls remain unchanged.

## Proof

- Forward/reverse application checks, `git diff --check` and 1.95.0 rustfmt checks passed.
- Isolated Rust test with pinned pure formatter code plus real Contracts DTOs and enum values: **7/7** (two stock display tests before and after, two differential tests, one allocation test). **512** behavior picker JSON comparisons (0–127 configured modes, optional and Unicode labels, default/unknown/actual selection) and **864** complete selection-menu comparisons (including legacy display, empty/nonempty model and effort choices, duplicates, missing selections and catalog failure) matched byte-for-byte.
- On this x86_64 build each choice occupies 72 bytes. With one configured mode or one reasoning effort the corresponding formatter requests **216 bytes less** in total and makes **one fewer allocation/reallocation**. The resulting choice vector has capacity 2 rather than 4, i.e. 144 fewer reserved bytes. With two entries the request reduction was 144 bytes, with 3/4/16/128 entries 72 bytes. Empty-list calls were unchanged. Example: full selection formatting with one effort 27 → 26 requests; behavior picker 10 → 9. These are function-local allocator numbers, not whole-app memory or latency.
- Test only constructs and renders inert DTOs. No configured mode was applied, no tool was used by the test subject; provider/network, full workspace, GUI and end-to-end settings were not run.

Prepared stand: `python3 w165-core/verify-menus.py core w165-core/ready.patch w145-core/candidate.jsonl rustup/toolchains/1.95.0-x86_64-unknown-linux-gnu/bin/rustc`.
