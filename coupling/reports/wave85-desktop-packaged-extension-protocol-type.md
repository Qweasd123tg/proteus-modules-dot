# Portable uses the same extension-protocol JSON type as developer readiness

Source: `Proteus-harness/Proteus-desktop@f4c129e9fefeb143a3ff568445f532fd6d0ec19b`. Prefix: exact `Qweasd123tg/proteus-modules-dot@c1346ea525cc78b10154b1be26e55bc7f9aea900` #0326 → #0327 → #0328. Their Git blob IDs and byte lengths matched the exact Dot tree. No full checkout/build is implied by the thin Git tree IDs below.

## Cause and change

Desktop's Rust extension manifest declares `protocol: u32`. Python readiness had already rejected JSON float syntax such as `4.0` and `4e0` (#0326), but Portable's extension compatibility collector inserted the float into a set and compared that set with `{4}`. Integer-equivalent JSON float syntax passed that comparison.

The pre-existing ready validator is factored into `runtime_paths.validate_extension_protocol` and called at the existing Portable comparison pass: final stage, Desktop-only update retaining extensions, and extensions-only source preflight. No additional JSON parsing or reads, and no change to the existing version-mismatch check, feature/installed ID rules, command checks, or publication flow. Shape-only input completeness, the packaged Desktop provenance path (including its missing-protocol diagnostic), and the no-native ready path remain unchanged. Thus a joint update can repair an old input whose extension protocol is present/hashable but incompatible.

## Offline evidence

- Use the exact `examples/catalog/client/demo/extension.json` (Git blob `da5fd4e36d201e0dd09164e0e2a7ebbf3468a1e8`). Change only the raw `4` token to `4.0`/`4e0`, keeping its installed basename `catalog-demo`; use that manifest's command path only as an inert executable fixture. The unmodified vector passes byte-for-byte.
- RED: on the published prefix both new tests reached successful publication instead of raising `SystemExit`, including a Desktop-only update retaining bad `4.0`. GREEN: 117/117 in `test_release_runtime_paths`, `test_release_portable_compatibility`, `test_release_cargo_binary`. Invalid stage preserves the prior Portable's file bytes and modes, is not published or archived, and leaves no stage or `.previous`; Desktop-only refusal precedes mock Desktop installation. Joint repair succeeds.
- A further 10 cases used the same stock synthetic setup: source basename `demo` is still valid for integer 4; decimal/exponent rejected before any mock builder. `--reuse-binaries` rejects float/exponent, bool, negative, out-of-range integer, null and string in the extension manifest; old files/modes remain unchanged. Existing suite covers missing/unhashable extension protocol in shape-only read and missing Desktop provenance.
- Production Rust and Desktop provenance-record validation were not changed; no real Cargo, native runtime, CI, install or release exercised. The mock runner and fixture executables do not stand in for a native build.

## Reproducibility

Thin Git baseline `0a68a6447743f548c192cfa4ff44f1b8e88536c1`; after #0328 `d9c5dc88883f072e2865585381f89ea1a9baba76`; after this patch `0e617b17109a1f0415dca414fee3edfe9b7f5315`. Strict `git apply --cached --check --whitespace=error` and actual apply performed in order followed by strict actual reverse of every entry; original byte-and-mode tree restored. No warnings or errors.

Patch `desktop-share-u32-extension-protocol-validation-with-portable.patch`: SHA-256 `03418a9d7839546cf50e1e7229a52cedd8d455d16a50352c84b2c6927d31fa91`; Git blob `cb5c1ed34d39652afb4f1a407ac9cbedade26feb`. Treat it as following #0326–#0328. Logs `red.log` (two expected failures), `green.log`, `extra.log`, `strict.log`, `strict.stderr`; source/reuse matrix `verify-packaged-protocol.py`.
