# Wave 90 — actual bundled reachability and ordering parity of Wave 89

Exact Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`, Dot `34d73a22696752ab09337b711b1ac6bd2bfb2f22`, candidate Git blob `22b11b8cd63792c223f6b836fa227d9b13e0dc26` / SHA-256 `df86abb599731e3082253ab0a41580e1f6654cfe9e506e29d2095a467f898103`. No product edits, build, install, provider, or GUI.

**Disposition: reachable on stock bundled-only discovery, but keep as candidate.** Default first-frame behavior has no demonstrated nontrivial gain; saved nondefault order is the concrete case. Mixed roots regularly fall back. No claimed frame-rate or allocation improvement.

## Actual release inputs and ordering

- Desktop `repositories.json` pins Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25`; audited the untruncated Git tree and each of its 13 package manifests. The exact workflow builds the portable bundle; Desktop `scripts/portable.py:128–132` passes its `share/extensions` to the pinned Extensions packager. `package.py:78–95` stages each `packages/*/extension.json` in the package folder name. Exact source manifests all say protocol 4, all IDs equal their directory names, and **none has surfaces.activity**. No assembled ELF/actual shipped release installation was inspected.
- Desktop `src/declarative/manifest.rs:241–264,290–338,378–386,613–620`: source-set discovery sorts paths **within** each root; valid IDs are exactly the ASCII folder name. A stable one-root Linux Portable scan is strictly increasing by the candidate's ID comparator, even if some packages fail validation. An existing user path removes the bundled ID *before* user discovery, including a broken override. The user slice is appended, not globally merged/sorted; for example overriding context moves it after usage, whereas overriding usage alone still leaves strict order. The strict runtime check also catches ordinary interleaves where a user directory appears between shadowing and its separate scan. No need to assume cross-root uniqueness for correctness.
- `src/ui/extensions/declarative/mod.rs:76–109` caches this exact discovery vector and clones its references without reordering. On ordinary Core chat rendering, `chat/composer.rs:28–35` still calls `chat/activity_dock.rs:129–156`; no stock activity surface means old sorting work was genuinely unnecessary whenever saved explicit order triggered it. Admission/rendering and activity cleanup/selection are downstream and unchanged.
- With default empty ExtensionPreferences.order (preferences.rs:524–532), the old bundled-only path already returns the checked vector, then rejects every package in one pass. Both paths do 12 strict-order comparisons and scan 13 packages; the candidate retains in place while the old collect may itself reuse the owned vector. Actual allocation, capacity retention through the remainder of the render, and timing have not been measured. Do not use the hypothetical 128-extension case as typical stock speed evidence. With the exact stock IDs and a complete saved ordering, the old pure algorithm performs 273 ID comparisons (three 13×14/2 searches), while the candidate performs the 12-order check before dropping all activities. These are model-derived counts, not timings.
- The fallback is the original order algorithm then filter. If two entries share an ID and only the later one offers activity, it must not become visible by filtering the catalog early; fallback still uses the first installation before filtering. Saved duplicates, missing saved IDs, lexicographic ASCII prefix cases (a-10 sorts before a-2), and per-window disabled state retain both result identity and exact order.

## Native acceptance

Compile the unchanged prior candidate with its `activity_order_is_the_full_catalog_order_filtered_to_visible_surfaces` Rust test. Exercise actual `manifest::discover_sources` in a synthetic temporary bundle + user root for three cases: bundled stock/no explicit order, bundled with saved reverse order, and an earlier user override plus independently disabled/missing package. Confirm route/visible IDs/order identity against baseline, including duplicate first-winner fallback and default built-in pending indicators. If performance is the reason for promotion, compare paired renders of the *same ordinary Core chat / synthetic status updates* in the first two stock configurations, and report default and reordered separately. Do not merge merely because theoretical comparator counts improve; no native/whole-application metric is available now.

## Independent Python model

The oracle uses an insertion-ordered first-winner dictionary and reconstructs saved prefix + first-seen suffix; the candidate side separately follows the vector order procedure. Staged filesystem cases use only inert fictional manifests in a private temporary directory and mirror the exact discovery sort/append/shadow sequence; production Rust was not run.

```text
stock: 13 discovered; fast; visible activity ids []
late-id-addon: 14 discovered; fast; visible activity ids ['zzz']
early-id-addon: 14 discovered; fallback; visible activity ids ['a']
override-context: 13 discovered; fallback; visible activity ids ['context']
override-usage: 13 discovered; fast; visible activity ids ['usage']
broken-model-shadows-bundled: 12 discovered; fast; visible activity ids []
mixed-user-order: 15 discovered; fallback; visible activity ids ['00', 'zz']
20042 identity/ordering checks against independent first-winner map
Default stock: empty custom order, 12 ID comparisons either way, zero activity rows
Stock with complete saved order: 273 -> 12 modeled ID comparisons; not a timing
```

## Pinned package manifests

```
packages/context/extension.json 8f7659db4a5e6afeecb481ec38ec79dee1c1c883
packages/files/extension.json 277cc35dca8bcb28e5658501a1e2cb679700cd11
packages/git/extension.json 31aeabc25194638da6ac8fd269d0e56109dc5f2d
packages/json-render/extension.json 1b931c49dad224e11aba11130c9a5274a13c2a52
packages/markdown-render/extension.json 1ec9beb5bd8d5606d9116354ca34948532e60592
packages/mermaid-render/extension.json 0941399bed0f7ccaaab87907ed1a07c5169a651c
packages/mode/extension.json d630bbe3fcf6f14198612b000ec9961388640961
packages/model/extension.json a41a9bac3b40abb27255542c18cf1d9968b99129
packages/plan/extension.json 0efb67b2b43a7ed35f372d4eb72cb505c26ed7ba
packages/quota/extension.json 940b089f9214e132b2926c1aa8acd84b92854af9
packages/terminal/extension.json d8a7d73fae570d82c29a420e2dd2ce77e08d0260
packages/tps/extension.json a77364014c66e01be1965f762d2fa3206f953f8d
packages/usage/extension.json 161d0797b964a5c8ab86d7be0ad8164ff63a7551
```
