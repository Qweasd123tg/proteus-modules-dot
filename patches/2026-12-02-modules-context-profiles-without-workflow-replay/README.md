# Compare context profiles without Workflow Replay

Modules base: b0c70affb93bcb8cce5bfdf27e4c8a3d1f70dc88.
Result tree: 5d9fd85bc7762684a5cda92aebd51e52c50f97e4.
Configuration fixture: Core ae63596b58bdf19dd676a1d495e933e90d22a9e0.

Apply using git am modules.patch. A clean application reproduced the tested tree.

The config-only swap is tested with the actual standalone workers prepared by
package.py --profile dev --print-artifacts. In both variants the model input
includes project instructions. The search variant also includes the exact
source line; the baseline does not. Both use the same initial source bytes.
After changing the source, cold opening returns the saved answer, and the
journal (including the recorded model request) remains byte-identical.
The loopback API is synthetic; no real provider calls or changes to tools
and permissions. This is a saved-history check, not workflow re-execution.

Passed: cargo test --locked --offline -p proteus-reference-module --test
context_profile_swap, with PROTEUS_TEST_MODULE_ARTIFACTS pointing to the
package.py-generated dev manifest and the required fixture root and storage
worker set. One integration test covering two configurations.
