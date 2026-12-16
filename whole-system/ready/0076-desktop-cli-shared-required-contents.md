> В этой серии опубликован вариант для общей цепочки (`02ddb3af`). Вариант на чистый свежий Desktop описан для сравнения, отдельно не считается.

# The CLI packager and installer agree about the terminal bundle

`distribution-cli-contents.patch` applies to Desktop
`8814d334d39484e34da734d324d1e34ff415cc53`. The CLI splitter already uses
the standalone installer's filter for GUI-only paths. It now takes the
minimum five archive entries from the same place instead of carrying a
second copy of the Core/TUI executable paths, default profile, updater and
release manifest. Existing setup, update and rollback still use one
standalone `install.py`; no added files, CLI options or dependencies.

The requirements at each stage remain distinct. Packaging still requires a
file for each of the five entries. Installation still checks execute bits,
runs TUI's independent `--version`, checks Core/Desktop against the
release manifest, and requires the model-pack manifest. The old 0.2.0
bundle can still install without an embedded updater; new CLI packaging
still requires one. Checksum, platform, provenance and retention rules are
unchanged. This consolidates one contract (+14/−10 source lines), not a
runtime optimization. The version grammar is deliberately untouched:
its separate unification is already Dot #0531.

- CPython 3.12.16 and 3.13.5, 140/140 selected repository tests on each side.
- Bit-for-bit same CLI archive for each of three input orders with the
  same embedded installer; all five omitted required files gave the same
  failure. Eight actual local installer invocations per side and Python
  accepted/refused the same fixtures. Full, --cli from Full, split CLI
  and 0.2.0 without an updater all launched a stub TUI with an independent
  `0.1.0` version while Core reported `0.2.0` or `0.2.1`. File contents
  and execute modes matched, excluding the installed updater source and
  the receipt's archive digest as applicable. Missing model-pack,
  nonexecutable TUI, TUI startup failure and wrong Core version still
  refuse activation. No real GUI/Core/TUI binaries were built.
- Checked full-tree Git application and exact reverse:
  `b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64` →
  `29ef6775d36063da465439715e67476c415394c6`.
- For the earlier local distribution stack, only use the alternate
  `0076-desktop-cli-shared-required-contents.patch` instead of the main patch.
  Its exact base `9dd8dcaa8e51f59e6c54b4f0a81243ab7d13240f` includes
  the two-pass splitter/helper gates. Git application and reverse were
  checked against `8be0b6163e4d252f4327820bc46fb7afe2c549c6`.
  Here 148/148 selected tests per side (both Python versions) and the
  same A/B archive/install scenarios matched. It's the same change, not
  an additional patch.

Logs: `cli-contents-verify.log`, `cli-contents-{before,after}-python*.log`,
and `cli-contents-witness-*-python*.log`. No publication or remote CI.
