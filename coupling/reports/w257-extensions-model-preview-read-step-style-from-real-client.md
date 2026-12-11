# Model: settings preview uses the real client's stepper protocol

**Source:** Proteus-desktop-extensions `35aa975ae63bb1ff26965671550e1d261833e2eb`. Patch inventory: Dot `13ec2e0d79721da8a91e30c7be02756254f430d7`. Only `packages/model/src/main.rs` and `popup.rs` change. No public ABI or SDK change.

The editable example uses a synthetic Host with sample models, not the live session. That same Host had been deciding which form of stepper the *real client* understands. It only knows about picker grouping. As a result, a preview rendered by a client supporting an unselected step still emitted index 0 for a model with no matching effort, and never emitted the negotiated empty label. The ordinary popup already behaved correctly. The bundled A–D presets all have defaults: this is **not** a claim that their selected index was wrong.

A private, copyable `StepStyle` carries just the two independent presentation flags from the renderer, once per draw. The demo still owns its model, controls, and command handling. Its sample Host acquires no features, rights, pending writes or live data. Popup layout, picker grouping, badge composition and legacy behavior stay as they were. No persistent or cross-view cache.

## How to apply

* Unmodified source above: `ready.patch`, SHA-256 `a00e89cd713f3a4aa4cade89c87390bc44a8eec83efe0c7acb137b089e3e74e7`. No earlier patch required.
* For the cumulative Model/SDK recipe through W256 (#1287), with or without #0882: use **instead** `after-series.patch`, SHA-256 `8f0202d83279b7b807718b81e564cc31a15627f0da3a014089d71a38eeab33d2`. The existing `render_selected` shared by preview popup/badge is retained. Exact recipes: 56 entries `stacked.txt` (SHA `d63c2c143efd8753638aa51159005a7bb7343f3fdf5e64599c8cdb0553c9d7d3`) and 57 `stacked-882.txt` (`4d1c44f56df3cb2d6ac1e78a9e996dde40bc7be83fea17d89c8794892418481d`), scoped to model, mode, SDK; last two entries are the W255 and W256 alternatives. No claim of compatibility with arbitrary reordered subsets. Checked forward/reverse application and exact file bytes on all three trees.

## Native validation (local, no network)

Rust 1.95.0, exact stock/series SDK, synthetic host events through actual process stdin/stdout. No provider, credentials, Desktop GUI, or whole-app performance measurements. These counts are **per pair**, not six independently engineered fixes:

* Model unit suite before/after: **30/30**, **47/47**, **48/48** respectively.
* **128** end-to-end sequences per pair with 64 combinations of independent support for unselected steps, empty text, grouped picker, popup layout, writable session and badge preview. Two independent demo views alongside real popup. Ordinary demo A → B retains 1 → 0, sibling remains at 1. A controlled external demo-model selection with no catalog default previously falsely selected index 0 in all 32 state-capable cases; now emits null. Legacy renderers still receive 0. All 32 empty-label capable cases get `Effort не выбран`; others do not. Next explicit demo effort selection remains 1. No demo session writes; the 32 authorized live comparison writes remain and nonwritable controls send none. All other frames/fields matched, modulo these two intentional fields in demo views only.
* Separate ordinary settings/session suite: **801** sequences, **2,786 byte-identical** output frames, including **337** `set_session` frames, 759 independent widget/action assertions per pair.
* Minimal independent reproducer: hello with `widgets.steps.state.v1` and `widgets.steps.empty_label.v1`, render a preview, then a demo `model` action carrying `{"provider":"new","model":"no-default"}`, and rerender. Inspect the final `type:steps`: before `selected=0` and no `empty_label`; after `selected=null` and the negotiated text. `regression.jsonl` sha256 `186c18e0f0d077f0a4bb0ffa96964cca7d0c345910d65dc074909c522793e051`. This no-default input is synthetic, not a fifth bundled model.

No upstream source changes, commit, or deployment. Performance and visual output on a GPU were not measured.
