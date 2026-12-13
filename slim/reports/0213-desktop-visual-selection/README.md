# Desktop: leave one path for selecting a visual document

**Verified: isolated Rust units.** No GPUI window, installed application or personal settings were used.

Base: `Proteus-harness/Proteus-desktop@19d44da359ef4827deb4bca2c02649a86b19e731`. Dot reference: `b0f8b832a3ee608bdaa726a79496b7e7d1e99884`.
Patch SHA-256: `1e3a54da1f766ef467d0462cd33b0f8f6acddcda8d38f00f4c397814bcfa4b03`.
Tree: `45ea453eae397df872cf06bf29b6ff64c13a46db`. Product 239 → 212 lines (−27); tests 268 → 274 (+6). Net −21 over four files. Not a performance claim.

## Why these methods, not the UI

- The binary's private `src/visual_config/selection.rs` provided two synchronous helpers, `select_manual` and `reset_to_auto`, whose only callers were in the two-window unit test. These operations are not the path the product takes. In `src/ui/prefs/visual.rs:122–132,219–280`, manual intent is recorded before loading, stale loads are rejected by generation, and automatic selection already calls `registry.resolve`. Using a synchronous setter here would erase that distinction.
- `VisualConfigRegistry::unbind` had no callers. Actual unbinding (`src/ui/settings/configurations/visual.rs:93–100`) cancels the pending intent and removes by the stored key rather than demanding that the file still exist. Scrollbar cache methods with the same name take no path and are unaffected.
- The private file is retired. Types and `WindowSelection::apply_agent_binding` live beside the registry without changing their original reexports or implementation. Registry resolution, bind, set_default, canonicalization, file I/O, serialization rules, permissions, settings actions and GUI code stay unchanged.
- The one affected test still checks validation for the chosen path, a late binding, two independent selections and reset. It now exercises true/false returns of the real automatic binding method and exact equality of reset and second-window state. No claim about asynchronous window behavior follows from this pure unit test.

## Checks

Source checks: strict apply and reverse in isolated Git index and sparse checkout, rustfmt (edition 2024, skip_children), `git diff --check`, production region byte checks and all 12 visual test identities. Both orders with Dot #0015 yield `d9980a18304b679f6355721495526ba979d45f70`; each reverses to the pinned base. See `source.json` for exact references and hashes.

`python3 -B verify.py /path/to/Proteus-desktop /path/to/candidate.patch` repeats source and fixture assembly checks without compiling. No worktree writes to the supplied checkout.

## Native isolated checks

Two comparisons with rustc 1.100.1 (20ddd0171), edition 2024, --test, opt-level 0, debuginfo 0, strip=symbols, codegen-units 2 and -Dwarnings:

| Paired inputs | Before | After | Exact normalized trace |
|---|---:|---:|---|
| Desktop → Desktop + this patch | 16/16 | 16/16 | 324/324 transitions + 9/9 serialized registries |
| Desktop + #0015 → Desktop + #0015 + this patch | 16/16 | 16/16 | 324/324 transitions + 9/9 serialized registries |

These are the same 16 tests across four trees, not 64 unique tests. The 12 real visual tests include JSON/TOML round trips, metadata isolation, old defaults, canonical and alias paths, preserving earlier values on failure and a two-window **state** test. Two adjacent real tests cover ordering and badge names. Two extra fixture tests check `SelectionOrigin` serde spelling and 3 possible defaults × 3 bindings × 4 agent inputs × 3 initial origins × 3 initial paths. Per tree: 108 manual no-ops, 114 errors preserving prior state, 85 automatic changes, 17 unchanged automatic selections. The per-tree trace hash, after replacing the ephemeral fixture folder only, was `729df514ff8e9260fffaec6442b0883872da8ceb71406e0da2fc9b201c187f5d`. Logs: `tests.txt`, `tests-0015.txt`.

The native fixture compiles the entire real `src/visual_config` subtree plus badge and ordering modules, the pinned visual and registry definitions from preferences and the driver enum. Unrelated inactive preferences use inert aliases only in this isolated fixture. It does not check a GPUI window, the async loader, the complete Desktop or an installed product.

To reproduce on Unix, add `--native` to the source check above with matching Rust 2024 `--rustc`, `--serde`, `--serde-json`, `--uuid`, `--toml`, `--anyhow` rlib paths (Serde derive, UUID v4, TOML parse/display) and repeated `--dep` directories for transitive dependencies. For the second pair also supply `--prior /path/to/slim/ready/0015-desktop-visual-defaults.patch`. Only the exact prior SHA-256 `096a2d34dacaf51bec88f8e67a15dc0840c493a0a3a8e698f145bc4ae82688f9` is accepted. The prior is optional, not a prerequisite for this patch.
