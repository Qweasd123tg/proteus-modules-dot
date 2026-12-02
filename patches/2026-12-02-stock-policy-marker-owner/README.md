# Desktop: do not complete stock-policy migration with old bundled profiles

Apply `desktop.patch` with `git am` at Desktop
`5289b5470ca48d32662d873bba8fcacb5a93ca1d`.
Expected result tree: `04243130026d979eb41f297a55f4ea9b952a91ed`.

Desktop and its bundled Core revisions are independently selected. The launcher
used to mark the migration complete even when its bundled Core profiles did not
contain the new stock policies. A later launch with the updated Core then skipped
pristine profiles and fragments. Keep the version check at the migration owner:
the shipped default must carry both tool discovery and scoped hook policies
before the migration can be completed. The launcher and migration use a new
marker so installs that already consumed the old one are re-evaluated once, with
the same exact-byte match that protects local edits. No release pins, profile
policies, permissions, or binary selection changed.

The old Core pin `9086414315e7` has neither policy in bundled `configs/config.toml`;
the current Core `e8cea0fb104d` has both. Synthetic real shell-launcher regression
(old bundle, partial bundle, stale v1 marker, updated bundle, already-current
bundle) fails the unpatched Desktop and succeeds after the patch. It confirms the
pristine named profile and fragment migrate, and a customized profile is kept.
This is not a Native GUI or full Portable release build.

Independent clean application reproduced the exact tree. All 199 Desktop
script tests passed with the project Rust toolchain on PATH.
