# Skip terminal toolchain preparation for a client-common-only test run

Base: Desktop `afe983453c216e8da50f6e935be5c788995b8ee4`.

Before: scripts/test.py treated the exact client-common selection as potentially GUI/terminal and locked and prepared Ghostty/Zig before the selected Cargo test. After: the known headless package follows the same path as Diff/Tabs/Codex Client. The package has no build script or native, terminal, or GPUI dependency; the conservative Cargo.lock closure confirms this. Feature overrides, mixed graphics packages, full/workspace/unknown scopes and optional extension checks retain the old behavior. This removes no tests.

Checks: all 25 test-runner tests before and after; a 768-case inert routing matrix left Cargo selection, licenses, and explicit extension prep intact (162 selections skip only Zig). All six client-common Rust tests linked and ran from the pinned source with the matching existing dependency artifacts. Not a wall-clock Cargo or complete Desktop build comparison.

Применение: git am 0001-desktop-client-common-headless-tests.patch
База: afe983453c216e8da50f6e935be5c788995b8ee4
Коммит: 53d62c6abd65d7071d36e83b80194fc7112984ea
Дерево: f0cd5397d4680e0637ed7a8d99157f942e10045f
Компонент комплекта: desktop
