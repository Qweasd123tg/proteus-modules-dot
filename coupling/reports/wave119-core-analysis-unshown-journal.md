# W119 — Release unshown payloads before building analysis steps

- Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`, base tree `0de6d898279f6699b67db599c2fe49f5099446b2`; Dot inventory checked through `4eb9c068e7a43ede3893c74369c3dc2b6984f9cc`.
- `core-analysis-drop-unshown-journal-payloads-before-details.patch` SHA-256 `bee03b5f855e0bd70e9404b5475538edbc0f2195a56e26142924b6ef68d579fd`; exact candidate tree `9453933ec4dd504048603bc2a5acc16b2971f769`. Fresh-index forward and reverse exact. Source-only composition with #0350 in both orders yields `fbb510195d1e749e3e14f8dc45f5e9480287485d`.
- Only the existing post-validation retention filter for the read-only `/analysis` changes. Explicit context-build requests/responses and history mutations without compaction reports are already ignored by the detail renderer. Discard them in the first, existing pass so their owned payloads don't overlap with detail construction and so the detail pass need not visit them. Still record the source sequence **before** filtering. Keep the turn catalogue, selected/latest turn choice, compaction reports, hook diagnostics, source-order model/tool steps, and absent-turn errors. No validation, journal write, context execution, approval, session changes, history endpoint, or protocol changes.
- This does not avoid loading or verifying the journal. The record Vec allocation itself is not shrunk. Measure retained payload at the phase boundary, not peak startup/process/decoder PSS.

## Native verification

Exact candidate `cargo +1.95.0 test --frozen -j2 -p proteus-core --lib --no-run --message-format=json`, followed by the exact freshly rebuilt ELF filter `app_server::http::analysis`: 3/3. ELF SHA-256 `32245d5d17daecf8a1ed5f073d3ead3cac861bd720a570eb3eb5f4a1535767aa`. The new test writes disposable session records via the real local reference/storage fixtures and reads them through the ordinary cold analysis helper (including source validation, but not a live HTTP socket); it preserves the revision of the ignored final row, still displays the preceding compaction, and asserts unchanged journal bytes. The existing hook-diagnostic and historical detail tests also passed. No real model/tool, user session, GUI, or full Portable run.

## Native A/B boundary witness

`run-witness.sh` builds an independent instrumentation-only Core ELF, with the old and changed projection functions extracted verbatim except for a payload census immediately before the same real `turn_details` call. Cloned identical synthetic input contains eight context builds and eight plain history appends, with eight 512 KiB context chunks and eight 512 KiB text messages. The default and explicit selections each produced **byte-identical report JSON**, identical source revision, and **25 → 1 records / 8,388,760 → 0 unshown text bytes** at that boundary. An absent ID produced the same error. This witness does not estimate allocator overhead, OS pages, full decode peak, or whole-application memory. `witness.tests` contains the exact observations and `witness.elf` the ELF hash. The instrumentation was not included in the patch.

[Сценарий A/B](../diagnostics/wave119-analysis-unshown/witness_fixture.rs).
