# Core: verify worker parking through actual tool invocation

Apply core.patch with git am on Core
e8cea0fb104def9c47df87f0ef50841b5f55cebc.
Result tree: ed213459e73cbb3b2dd42cff884e91092e432d0c.

The old fixture expected the opted-in tool worker to remain alive after catalog
discovery. Since 8889d23, a tool-only worker configured for idle release is
parked during assembly, and schema discovery can use its validated metadata
without starting it. The updated fixture checks both and makes an actual
read-only stdio tool invocation returning a constant. Once it answers, its two
exports share one release, and the non-opted-in worker stays alive. No code
outside the test, launch setting, permission or worker behavior is changed.

Clean git am reproduced the result. With the Core deletion patch from #1276
applied as well, the combined Core tree is
cfb3e6a5b519a8f8f6f9d73672e1a28c6b714d77.

Full Core library suites: unchanged production code plus this test, 834 passed;
with Workflow Replay deleted, 779 passed. Three ignored in each. The
configured local fixture processes included exact fresh Modules storage and
a compatible locally cached reference worker. No Portable claim.
