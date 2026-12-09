# Wave 83 — reuse the catalog extension manifest in Python conformance

Exact Desktop `Proteus-harness/Proteus-desktop@f4c129e9fefeb143a3ff568445f532fd6d0ec19b`; Dot `Qweasd123tg/proteus-modules-dot@f51da575a0c748cc7d4a5fc282ec6ba90b89cb1e`. Published #0326 (`6c6c90fd1990b0c12f52d4d5b0d786158873a367`) and #0327 (`d1b3bcd0566ae42df7ef4b27708eccee644658c0`) each apply strictly in a fresh thin checkout. Combined **69/69** stock Python tests in `test_release_runtime_paths test_release_portable_compatibility`. Both reverse strictly to the exact original file bytes and modes: `0a68a6447743f548c192cfa4ff44f1b8e88536c1` → `70b608881d287867703758e9564ec588bdf87d42` → original. No new product patch.

## An existing shared vector reveals an installed-identity gap

Use Desktop's committed [`examples/catalog/client/demo/extension.json`](https://github.com/Proteus-harness/Proteus-desktop/blob/f4c129e9fefeb143a3ff568445f532fd6d0ec19b/examples/catalog/client/demo/extension.json) (Git blob `da5fd4e36d201e0dd09164e0e2a7ebbf3468a1e8`). The original folder is `demo`, declared id `catalog-demo`. The existing [Rust catalog fixture](https://github.com/Proteus-harness/Proteus-desktop/blob/f4c129e9fefeb143a3ff568445f532fd6d0ec19b/src/catalog/tests.rs#L479-L519) already relies on that distinction: source folders may have a different basename; the final installed folder has the declared id. [`manifest::load`](https://github.com/Proteus-harness/Proteus-desktop/blob/f4c129e9fefeb143a3ff568445f532fd6d0ec19b/src/declarative/manifest.rs#L378-L386) explicitly rejects mismatched ids when loading the installed folder.

Reused that exact example in private fixtures for actual Python `require_extensions(native=...)` and `read_record(verify_compatibility=True)`. Both consume the same staged metadata and genuine Desktop's existing protocol/feature source; all subprocess calls were forbidden in the vector witness. Its executable-marked placeholders were never run.

| Same catalog vector, installed layout / perturbation | Ready preflight | Packaged compatibility |
|---|---|---|
| Exact original JSON in `catalog-demo` | Pass | Pass |
| One supported requirement | Pass | Pass |
| The same supported requirement twice | Reject | Reject |
| Numeric protocol spelled `4.0` | Reject | Pass |
| Exact original JSON in `demo`, tested **as installed**, not as a source tree | Pass | Pass |

The latter row is a demonstrated Python false green relative to the explicit Rust installed-path rule. Reuse this checked-in catalog fixture as the bilateral acceptance vector: take the expected installed basename from the fixture's existing `id` and contrast it with the checked-in source basename, without a new schema or manually maintaining a second manifest. Keep this identity check at final ready/packaged installed roots, not arbitrary catalog source directories. The `4.0` row separately documents that #0326 was scoped to developer readiness, not packaged type validation. #0327 already aligns both on duplicate requirements.

Rust behavior was checked in exact source, not measured from an executing native build. No Cargo, CI, actual package assembly, or native process. Companion script `verify-existing-catalog-manifest.py` and raw matrix `shared-manifest-vector-results.json`.
