# P8 / PR19: retention of displaced process-package versions

Test-only Desktop patch replaces the earlier narrow installer test in `src/catalog/install/component.rs`. Exact Git blob `6161278d9f389424bb48c5002f9e7b4ff0f0cff6` becomes `78e3575a4504268a91945d5b5bc145034b9e66c1`. Patch SHA-256 `dde97789fcf7c4f87c943476c15bdf93fd0d81ae72f95c9c96456235d78856e5`.

Uses the actual process-package preparation path, installs versions A and B to separate roots, remembers B for the same profile and calls normal removal of the displaced A receipt. Confirms the previous and current roots, commands, manifests and executable bytes remain intact. This tests retention by the cooperating Desktop installer, not filesystem immutability, cross-process leases or a license to delete packages.

Isolated native tests: baseline 9/9, candidate 9/9, candidate composed with the prior catalog discovery A/B and recorded ID/version/argv patches 10/10 (overlapping tests). The native harness uses the exact test file and unchanged folder-installation, preference and removal implementation bodies, an OpenSSL SHA-256 adapter with a known-value control, and local synthetic files. No GUI, ZIP installer path or external package run. Production code unchanged.
