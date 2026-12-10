# W182 · Desktop: a release license check may not certify an incomplete scan

Base: Proteus-desktop `97b0cf76ef8d664cb888bf399030db1a493a71ac`. Compared against Dot `d6c5fef677f6a09f669fddd246d4fae3bd4ae8a0`; #0061/#0345 are represented in this base, #0624/#0760 touch separate rules and also stack. No upstream edits.

The release gate runs this checker on the pinned extensions repository as well as the ordinary Desktop tooling. Both Path.walk with no error callback and recursive glob can omit directories they cannot list. The old CLI printed `licenses ok` even though it did not know if those directories contained relevant manifests or source. Use one pruned, non-symlink-following os.walk for all supported Python versions, raising listing failures and reporting the affected path at the command boundary. The independent scopes stay different: a package manifest below build is excluded, but Rust source below an Apache crate's build directory must still be inspected. Per-crate notice, source attribution and link rules are untouched.

## Verification

* Real CLI subprocesses as an ordinary Linux user, with a temporary fixture checkout and directories temporarily made unreadable (mode 000), separately for package discovery and Apache-source discovery: stock returned 0 / `licenses ok` for both; the patch returned 1 for each, named the affected directory, and emitted no success line. With the same mode on excluded target or .git trees, both versions still succeeded. All modes restored in finally.
* Baseline vs patched enumeration as a separate sanity check on an existing readable Desktop checkout (`f4c129e9fefeb143a3ff568445f532fd6d0ec19b`, not the patch base): identical sets of 14 Cargo manifests across that tree, 478 Rust entries under src. No performance claim.
* Exact pinned checker suite including the new regression on Python 3.12.16 and 3.13.5: 13/13 per interpreter; stacked after #0624 and #0760: 14/14 per interpreter. `python3 -m unittest discover -s scripts -p test_check_licenses.py`. Preserved ordered path assertions, linked Rust files and generated/admin-directory exclusions; there are no longer two discovery branches to exercise.
* `git diff --check`, clean pinned apply and stacked apply passed. No compiler, portable package, GPU, network or upstream checkout mutation. Python 3.11 / Windows not executed.
