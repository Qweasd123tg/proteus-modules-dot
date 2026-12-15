# ARCH204 #1006: one doctor report exit

Core `99d1f6b9dca80b58d55a2cfea3c3d47230c52b2a`; Dot
`5338db2e213f985340fdd55a4a977bbcc73a8050`. Production +14/−21.

Doctor previously printed its report and chose the error result in
four places. Failures loading profiles, constructing a module catalogue
or assembling a plan now add their existing error row and hand off to
the same finalizer as ordinary completion. Still stop at the failing
stage. The report is printed once before the result. Warnings do not
become errors; the stage label, error chain, row order and failure
string are unchanged. No runtime, configuration validation, launch,
permissions or public-protocol changes.

Strict application/reversal and insertion first/last on fresh Core,
fresh Core plus #0952/#0964/#0970/#0976/#0982/#0988/#0994/#1000,
historical stock `ef797c48ce4b10e39b821d90f50b45593b26ff4d`, and
historical stock plus all 99 applied Core entries through #1005.
Every applied archive intermediate tree matched its ledger.
Fresh `dd5b7b5827d494e463eb18381d34f140f05355f7` →
`678eceb17fe9d0182dca7b6b126cfe9414bbe449`; archive
`1ff1427431a2dd67060068180c21c9fd59d6d4d4` →
`15b02e3e7f990f1d00355bbcd78cf44c074b69e8`.

Rust 1.100.1 focused native A/B, 3/3 tests each on current and
historical trees. Real doctor runner, report builder and table writer;
profile, module, assembly and storage inputs use controlled fixtures.
The current, current+8 and archive variants yield byte-identical extracted
sources for each side. The historical renderer differs in source but
produces the same output. The 576 scenarios (144 success, 432 expected
errors) compare one captured report, returned status and check order.
All four 357,926-byte traces matched (SHA-256
`1b8466ae4cbabcc842bb3953cb9bea3d48182ae052fd0c7175f9db7577a696ab`).
A mutation dropping the name of the failing stage was detected. No
whole CLI, real worker launch, Desktop or performance run.

Patch SHA-256: `60dfb60073d20518c843c24cbbcd3d57259eac6f553144f537e9d20c0fdaf4c7`.
