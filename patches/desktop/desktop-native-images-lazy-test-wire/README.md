# Start the native-images test server only when a test uses it

Desktop base `afe983453c216e8da50f6e935be5c788995b8ee4`.

Keep one temporary directory per fixture test. Open and close the synthetic server only in the six tests that exercise it. Generate PNGs directly for the standalone PNG case. The runner lifecycle tests, request checks, all 15 test identifiers and production code are unchanged. Cleanups close a started server before deleting the fixture's directory.

Real isolated temporary files and localhost A/B on seven relevant tests, three pairs: median 3.56→1.55s; all 42 runs of individual test cases passed. Four unnecessary server starts/shutdowns are removed per subset. No app runtime, Cargo, native display or full suite time claim.

Применение: git am 0001-desktop-native-images-lazy-test-wire.patch
База: afe983453c216e8da50f6e935be5c788995b8ee4
Коммит: 65021bd3ad236caff2e5e8cd4960f8fd804892d8
Дерево: dc64a9d8c348c4a34e5be22aa3320f68255888e0
Компонент комплекта: desktop
