# Desktop fitted picker: stop measuring labels when the popup width is known

Status: **source-only draft; native validation and performance HOLD**. No accepted DOT number, no measured CPU, memory or frame-rate improvement.

## Baseline and series

Desktop commit `413174aefabab1876ab9712aee37a784cf59a40e`. Only `src/ui/extensions/declarative/popup/width.rs` changes. Both diffs were checked strictly in memory against their respective input blobs, forward and reverse, without modifying an application checkout.

| Input → output blob | Artifact | Bytes | SHA-256 |
|---|---|---:|---|
| `fb959a064753ad52fbf380d27e569424146e7bbd` → `46f1cca9b17ce68d4d97642d1cf34f0bd89e60c1` | candidate.patch | 6080 | `ba1c138ccd4809da9939a03506e94fa2de305dc591d59bfa6b2b94ba9f47933e` |
| `46f1cca9b17ce68d4d97642d1cf34f0bd89e60c1` → `e2c530f5f3670a959f2f9d1ff09f9c7914ff8b6f` | tests.patch | 3732 | `c663ea2e6fe3768fba991012b81cc0746ac9c5dd88b4335a78c16d0f0bee72bc` |

The second artifact depends on the first and adds a test only. It makes no additional production logic changes. No dependency or pin changes. Prior label-discovery and cap-reuse changes are already in the baseline and remain untouched.

## Finding and conditional gain

A fitted BadgePopup has a maximum allowed width. When a picker is visited on a fit-cache miss, its minimum width, header (title plus search/back controls), and row width are measured. If the minimum or the already-measured header reaches the popup cap, other label measurements cannot alter the capped leaf width. The old code still shapes short option labels and group headings until a row itself reaches the cap.

The proposed helper lazily computes the same terms and returns the cap when a finite positive cap has a finite minimum or header witness at or above it. Otherwise it evaluates the existing row traversal and maximum in the existing order. The caller still applies the same cap, caption slack, padding and cache behavior. The shape style, group handling, popup layout policy, filter, selection, controls and virtual rendering are not changed.

The schema allows 5000 unique options. If each short option label is below the cap and the header already reaches it, **5000 option-label shape requests → zero** in that fit call (plus any group-heading requests). If the minimum alone reaches the cap, title measurement is also unnecessary. Fifty genuinely changed fitted-popup revisions could avoid up to 250,000 option-label requests under that condition. This is an arithmetic count, not a measured speedup; ordinary same-key redraws already reuse the width cache. Fixed-width popups bypass this fit path. Installed producer frequency remains to be established.

## Equivalence plan; not executed

The initial source patch adds explicit panic-on-unneeded-measurement witnesses and 320 scalar combinations. The independent test delta adds 13^4 = 28,561 scalar combinations, including negative values, negative and positive zero, infinities and both signs of NaN, along with below/equal/above-cap cases and independent callback counts. It compares bit patterns after the same leaf cap, and compares raw maxima where no term was skipped. It also adds 120 nested ordinary row/column combinations with the existing stack, slack and padding helpers.

The actual GPUI Pixels implementation at the baseline is `vendor/gpui-fast/src/geometry.rs`, blob `26ff5952466fd68d541efdbe5ce3d10265e6c1c9`: partial_cmp with total_cmp fallback, and separate derived floating PartialEq. That is why the tests compare float bits, not equality on NaNs, and must compile against the real vendored type.

On an isolated Desktop checkout at the stated commit, with both patches applied and the locked native build prerequisites available, first enumerate registered tests, then run the narrow module filter. The package is `proteus-native` in the baseline Cargo.toml. These commands are proposed, not executed:

```sh
CARGO_BUILD_JOBS=1 cargo test --locked -p proteus-native -- --list
CARGO_BUILD_JOBS=1 cargo test --locked -p proteus-native picker_width -- --nocapture
CARGO_BUILD_JOBS=1 cargo test --locked -p proteus-native ui::extensions::declarative::popup::width::tests -- --nocapture
```

Check the list includes the two added tests and the existing width tests, rather than accepting an empty filter. A scalar stub or substituted f32 type is not a native GPUI test. Local extracted fixture graphs do not include the actual native text-shaping dependencies.

## Remaining native and performance gates

Use a validated actual Node::Picker through fitted BadgePopup/DeclarativeView; short unique labels and group headings at 1, 8, 64, 1000 and 5000 options. Exercise empty options and title, search/back controls, minimum/header just below/equal/above cap, nested row/column, narrow and wide windows, cap-only reuse and expansion, unchanged key as a warm control and actual changed root revisions as cold fit misses. Compare fitted width, native geometry, visible rows, selection, filtering and title. Measure actual shape_line request counts, CPU and allocations only for equivalent fit operations; examine cache warming/retention separately, since skipped unused labels no longer populate that cache. A native real-GUI run with the installed producer and ordinary non-saturated controls remains necessary.

No native result, memory/CPU gain, FPS gain, or whole-application benefit is asserted. Hold if the producer does not meaningfully exercise the saturated case, native results differ, or ordinary controls show a material regression.
