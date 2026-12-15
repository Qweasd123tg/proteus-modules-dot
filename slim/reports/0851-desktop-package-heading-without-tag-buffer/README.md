# ARCH178 Desktop: stream the package tags into their owning row

## Cut

`src/ui/settings/widgets/package_item.rs::package_heading_with_icon` used to collect an incoming iterator of erased tag elements into its own `Vec<AnyElement>` just to ask whether to mount a second line. That vector was then immediately consumed by the children of the GPUI row. A peek is enough: when there is a first element, give the iterator (including that first tag) directly to the same wrapping row. When there is none, no tag-row element is mounted and there is no additional gap. GPUI's own child storage remains. The `FluentBuilder` import in this module is no longer needed.

Applies to all five ordinary callers: a module's logo + lazily built slot chips, extension heading + origin badge, catalog result's single nested no-wrap facts row, catalog kinds, and catalog sources. The caller chooses the title/icon/logo/tags; those five call sites are unchanged, including branding, styles, current settings and actions. The first/last tag, duplicates which are separate nodes, intentionally empty tag content, inner no-wrap, outer flex-wrap, title geometry, and icon scaling are kept. No change to policy, profile state, package filtering, file/extension operations, or persistence. Net **+1 physical line, −36 source bytes**, with one owned staging collection eliminated and no new public layer. No application timing, allocation-count, RAM, or FPS claim.

## Checks and limits

* Ran the exact source file as Rust 1.100.1 in six variants: current clean/with patch, original clean/with patch, exact archival sequence/with patch. The test host uses exact vendored `ParentElement::child/children`, exact `Div::extend` in the default (non-stacker) fixture, exact `FluentBuilder` and real `SmallVec` with the vendor inline capacity 2. Style values and node identity are modeled; this is not a GPUI window, real painting, layout calculation, or a complete target build. Checked real call sites by reading their source in every variant; did not execute catalog actions or any runtime deployment.
* 7/7 tests in every variant. Matching SHA for 3,264 independent-oracle traces per variant, including four scale factors, empty/Unicode/ellipsis captions, arrays, kind/source shapes, per-module iterators with uninformative lower bounds, all-filtered streams, and nested no-wrap. A from-fn stream confirms one pass and no tag duplication; separate assertions cover intentionally empty-but-present tags. Seven compiling negative controls caught: always present row, trusting iterator lower bound, skipping first, reversing, wrapping removed, altered spacing, altered icon size.
* Strict full-index apply/check/reverse on all three trees, zero whitespace errors; all 87 historical Desktop entries were applied with matching before/after tree hashes and fully reversed. The historical proof excludes #0824 (unused) and optional qualified-license fixup. The optional R18 chat-table correction and this patch commute exactly in the archive. `rustfmt --check` passed. No remote writes or edits in originals.

| Base | Before tree | After tree |
|---|---|---|
| Current Desktop `60b0612f74337388fe4d42dd172a5083cd7d6db6` | `533ca65d278b52f9e08f4aeec408af3a7e9cf884` | `e34c2c576f03d7f5c20d65fabcda4177659d4015` |
| Archived stock Desktop `8814d334d39484e34da734d324d1e34ff415cc53` | `b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64` | `4c1a41283281c10e6a1799c5266bc2a92b68af8b` |
| Archived exact Dot `e4987d9873f5a147f01cc8d978d6e49050c33b80` through #0849 | `1b3f042433208ad2242f8f12bc1c66168f98fae9` | `a4c9245b36e4895225fc1c4ca9dbca4b42b27b47` |
