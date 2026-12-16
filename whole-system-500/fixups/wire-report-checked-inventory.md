# Report the extensions actually exercised (unnumbered test-tool fixup)

Extensions clean 80417ab0cb8dd26dbea1f21d3622b93769138e01; prior-100 865922bc1d3bc2fe4feb8a29d85ae80cbcae39a4. Patch wire-report-checked-inventory.patch SHA-256 1ff958dbe4698704fd77f4019c48bd30d700a1aae680587eeadb32f965bbb48e. No runtime, admission, SDK/public protocol, process setup, host lifecycle or packaging changes.

wire.require_ready already captures the validated pre-run manifest inventory and exercise visits exactly that list or aborts. The normal text summary used an independent post-run directory enumeration solely for its count. Now its count is taken from the same inventory as the messages. This intentionally changes a misleading status when directories change after exercise. Desktop portable source/delivery inventory and real wire message validations remain independent and untouched, so a read-only summary cannot stand in for either gate. No intersecting known patches on the two touched paths.

Native Python two-base proof (without Cargo, real stock packages, GPUI or real network; real local fixture subprocess, temporary package tree, mock API server):
- 7/7 readiness tests per pin. Previous probe, with the same new regression case, says “2 packages: 3 real protocol messages checked” when an unchecked folder appears after exercising one, and throws FileNotFoundError if the checked package folder is moved after finishing. Candidate reports “1 packages: 3 real protocol messages checked” in both.
- Both current wire CLI outputs on this fixture are byte-identical to old: 3 NDJSON records / 229 bytes, SHA-256 dab8b54ffe62f416ece99957aa5c3d11e93895ccf954e3410e9fa16d7b6e02d3. Existing negative readiness, execution bit test and explicit --build ordering tests still pass.
- Both touched-path strict apply, diff --check, reverse restore bdc1c383f98efbd6eac5e937e3c99109cf8c8d72 exactly; candidate tree 2da8c95ea8fb6a5dfdbabdd172787973e75c71de.

Details and reproducer: wire-report/gate.log SHA-256 ea4a21c73d80374f09b9f8c76230e062ae21d74f1e3e25e236e51e64952e98a5, wire-report/gate.sh and ndjson.py. Not part of numbered campaign.
