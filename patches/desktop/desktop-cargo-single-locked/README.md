# Keep Cargo locked without duplicating an explicit flag

Desktop base `afe983453c216e8da50f6e935be5c788995b8ee4`.

The wrapper inserted its mandatory `--locked` even when the caller already supplied it. Cargo rejects a duplicated flag before running any test. Let an explicit Cargo-side flag satisfy the same requirement. Apply to the main and the optional native conformance commands. Arguments after `--` belong to the test binary and remain untouched; the wrapper still inserts its own Cargo flag in that case. Flags, test selection, extension preparation, license gates and the lockfile requirement are preserved.

All 26 selection/runner tests passed, including all three ownership cases in the new regression. Inert argv matrix 11 shapes. Cargo 1.95 unit-graph check: duplicate rejected while explicit single flag accepted on target, workspace, and ignored-native gate (26, 894, 876 units). No native build or timing claim.

Применение: git am 0001-desktop-cargo-single-locked.patch
База: afe983453c216e8da50f6e935be5c788995b8ee4
Коммит: 18038cbdc059d8c8721cc6f76d7f92d6c8e55fbc
Дерево: 575ffc579db703528df9db96322ec8d50d196fcb
Компонент комплекта: desktop
