# Model picker: distinguish a configured provider from another provider's friendly heading

**Source:** Proteus-desktop-extensions `35aa975ae63bb1ff26965671550e1d261833e2eb`; inventory Dot `6165e39e6bf40c2bb7341733975e35250f2d44d9`. No upstream writes. Only Model popup and one regression in its existing unit suite.

## What changes for someone choosing a model

With both `openai_codex` and a separately configured provider literally called `ChatGPT`, the extension previously emitted `group: "ChatGPT"` for both. The same occurs with `opencode` and `OpenCode`. Desktop places adjacent choices under a single heading if their displayed groups match. Two offers with the same model name and label were visually indistinguishable even though their actual command values already carried different provider IDs. Core's config resolves providers by exact map key (Core `f274f531d8b9a5412cfb65a19e4f67d5b0c92201`, `crates/proteus-core/src/core/config.rs::selected_provider_profile`).

Only groups that collide among **currently visible** providers fall back to the literal IDs. A hidden group cannot rename its neighbor unless it becomes visible because it is selected. The existing group ordering puts collisions next to each other, so one neighbor of lookahead suffices: no second catalog pass, extra hash table or new protocol field. Qualified values, selected flags and choice ordering do not change. Searching groups follows the visible caption: during a collision, `ChatGPT` now matches the explicit `ChatGPT` profile, and `openai_codex` finds the built-in route. Without a collision ordinary friendly labels/search remain unchanged.

## Applicability

* **Stock:** `ready.patch`, SHA256 `d4e2878af7c3bad6ff75b88ea874c1ebd1ca89db36837090cc138891a4b85da3`, no prerequisite.
* **Cumulative Model series through #1299:** use **instead** `after-series.patch`, SHA256 `5ee027b302dd726303429abd60f2429b68c57298965155c7449700935ba8a840`. Verified on both the 58-entry recipe in `stacked.txt` (SHA `df1fbb848d3f4db9c6b9c759e1f8f0e8b7e97787825f48bd4e27670a85cb4ebf`; ends in #1299 ready) and 59-entry recipe in `stacked-882.txt` (SHA `b54d5be7f92bf10d93e06ecb2e089b9e76dadc2cbd7f5bf62a92699092fefea6`; ends in #1299 with-0882 alternative). Forward and reverse apply generated identical files on all three trees. Other orderings untested.

## Evidence

* Native Model suite on exact stock/series SDK: **30→31, 47→48, 48→49**, all passing, Rust 1.95.0. The regression alone fails on each unpatched base: selected `openai_codex` and the separate `ChatGPT` option share the same display heading.
* Actual paired native stdin/stdout processes with inert synthetic sessions: **160** combinations of hidden providers, current selection and reversed catalog order per base. **94** collision cases fixed; **66** unaffected grouped scenarios were byte-identical. Across these fixtures **112** previously merged headings became explicit. **192** actual qualified model-change writes and **80** selected-route no-ops retained correct provider/model; **80** legacy picker scenarios byte-identical.
* With five visible provider IDs, the extension's actual emitted rows were fed to the exact extracted `matching` algorithm from Desktop `5ca9b96b2cd65e94bed5ccda3d6b9f12a5913448:src/ui/picker.rs` (standard String substituted for GUI SharedString, eight normalized queries per pair). Without search: headings **3→5**, same five ordered routes. No window/compositor or real server was run.
* Ordinary settings/session control suite per base: **801** sequences, **2,786** identical wire frames including **337** intentional writes; **759** independent action/row assertions. No permissions, pending behavior, fallback, SDK or Core change. This is a picker correctness fix, not a performance measurement.

`regression.jsonl` (SHA256 `cfe60b8b9490810c44f0c79942f037643acad6b54bd661418ff43f58cd9a03c0`) can be piped to the local Model executable; inspect the last picker's option groups and their `value.provider` fields.
