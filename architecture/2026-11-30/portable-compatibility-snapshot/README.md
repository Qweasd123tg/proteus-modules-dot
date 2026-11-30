# Portable: read each extension manifest once per compatibility gate

Base: Desktop `70300f9db00670580e8d1f206ed2b4693500143a`. Apply
`desktop.patch` in the Desktop checkout. It composes with the notice patch
#1055 in either order.

The Desktop-only preflight, Extensions-only source preflight and final
portable compatibility check previously opened each manifest for the protocol
and reopened it for required features. Each now gets both fields from the
same JSON read. This ties the protocol decision and feature decision to the
same observed manifest and halves manifest reads within each of these gates.

No manifests are cached across folders, packages or stages. The final check
still opens the files actually staged after assembly; the separate structural
validation still checks required files and executables. Error precedence,
protocol provenance fallback for a source preflight, unsupported feature
diagnostics, and the direct developer runtime check are unchanged.

Run `python3 -m unittest discover -s scripts -p 'test_*.py'` with Cargo on
PATH. Tests count reads of two manifests in each gate and cover protocol errors
before malformed feature handling. Earlier staging tests still check that a
valid source does not let an incompatible newly built package be published.
No end-to-end release or runtime speed measurement.
