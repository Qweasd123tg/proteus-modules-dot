# W172 — Ship the license summary verified against the relocated archive

Desktop base: `97b0cf76ef8d664cb888bf399030db1a493a71ac`. Deduplicated against Dot `457621d6c5071dcee7d32bfe8ba2b210fa71a855`. One standalone diff; also applies without changes on #0529, #0654, #0686, #0732, #0748 and #0767 applied in order.

**User impact.** The release page offers a standalone LICENSES.txt alongside the binary tarball. The packaging command matched the staged tarball to its passing smoke digest, but copied the summary from a separately mutable build folder during source export. A changed README could therefore be published with a self-consistent SHA256SUMS while differing from the one shipped in the tarball. This is a release-artifact correctness issue; no runtime or public protocol change, no evidence that any published release was affected.

**Change.** The relocation probe records SHA-256 of the raw extracted `share/licenses/README.txt`. Asset packaging validates the raw live bytes against that proof and stages those same bytes; no second read of that pathname, decompression or new build. A missing/invalid digest in an old report prompts a new smoke; an early mismatch leaves the previous release untouched. Existing checksum, ELF/debug, clean-source, individual notice, lock and rollback gates stay in place.

**Evidence.**
- `PYTHONPATH=scripts python3 -m unittest test_release test_release_assets_metadata test_release_smoke_report test_release_symbols`: 45/45 baseline and after; 48/48 with the six compatible Dot patches. The existing metadata regression now covers a stale input, a late replacement and a legacy report without a digest. Cached-index application and diff whitespace checks passed.
- Additional A/B/stack fixture connected real `smoke_portable.probe` and `release.assets` to a tiny gzip tar with a CRLF/UTF-8 README and actual GNU ELF/build ID. Temporary Git source archives, debug tar, checksums, filesystem staging and publication were real. Product binaries, wire/HTTP replies and readiness were inert stand-ins; no provider or GUI.
- In two distinct scenarios (already stale summary and a replacement during source export), original published a mismatching summary **2/2**. Patched and stacked **0/2**: the first rejected before export and preserved every file in the prior release; the second published exactly the previously verified bytes. The healthy path passed. Missing or malformed proof rejected in four fixture variants without changing the prior release.
- No full product build, tag CI or production Portable run; no RAM/FPS/speed claim.
