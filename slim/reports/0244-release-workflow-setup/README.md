# 0244: One copy of shared release setup

Base Desktop `1a049e3a8f449ab8ec85f99806b25c1127e18e33`. [Patch](../../ready/0244-build-share-release-workflow-setup.patch). Tooling only: 237 → 231 lines, −384 bytes; no product change.

Share checkout, Python and Node setup, fetch of the pinned sources, and the list of Cargo cache paths across the verify and build jobs. Use the same YAML anchor/alias mechanism already used by the workflow. Do not share cache keys or the per-job Linux section. Action revisions/inputs, credentials, commands, trigger conditions, permissions and publish are unchanged.

PyYAML in four loading modes expanded before and after to identical workflow data (14,125 bytes of canonical JSON, SHA-256 `d33b1aacd13555486e2fb889fa4ed62fd11eadf404f9fb0d495a2c4eae43cb11`). Compared all 24 steps with all fields and a 256-case matrix of workflow inputs and dependency outcomes. Exact source apply/reverse tested. The patched workflow was not dispatched on a real runner and did not publish a release.
