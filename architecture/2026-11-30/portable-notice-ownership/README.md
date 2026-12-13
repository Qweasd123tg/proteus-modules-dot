# Desktop portable: one production path for notices

Base: Proteus Desktop `70300f9db00670580e8d1f206ed2b4693500143a`.
Apply `desktop.patch` from the Desktop checkout.

The full portable assembler already copies each selected component's notices
and writes the license index. A second `install_notices` function duplicated
that orchestration but was only used by one test. Remove the second entry point
and run that test through the actual `portable.assemble` function, stubbing
the binary builders and source-manifest write only. The per-component notice
installer, notice inventory, release metadata and runtime code are unchanged.

The revised test checks the exact path/content map of 31 notice files, including
all four repository notices, the index, both Codex-derived notice locations,
GPUI vendored code, Ghostty, Noto and the palettes. It seeds a retired Modules
notice so the path map also checks that replacement removes stale notices.

Reproduce with `python3 -m unittest discover -s scripts -p 'test_*.py'`
(with Cargo on PATH for the existing small fixture build). No complete release
bundle was built or published. No runtime performance gain is claimed.
