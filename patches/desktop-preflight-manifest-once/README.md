# Desktop: use one manifest read per extension at launch preflight

Desktop base `1cc3cdb4008e92975c3044c3ced6992720482076`.

The launch preflight read the same manifest for feature requirements and again
for protocol/command checks. Reuse the decoded manifest within that invocation.
Keep the all-package feature check first, followed by the same protocol and
executable checks. The helper still supports checking commands without a
Desktop source checkout. No persistent cache and no change to runtime validation,
Portable publication, or selected package sources.

Apply with `git apply --check desktop.patch && git apply desktop.patch`.
`python -m unittest discover -s scripts -p 'test_*.py'`: 186 passed.
The exact old/new preflight accepted the same existing 14-package bundle.
Counting Path.read_text calls for extension.json showed 28 → 14.
No full Desktop launch, release build, or elapsed-time claim.
