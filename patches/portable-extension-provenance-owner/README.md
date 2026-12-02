# Portable: use Desktop protocol provenance during extension-only updates

Apply desktop.patch with git am at Proteus Desktop
9bcadaea6d3b9572d790a5421522bf942f9dce99. Verified result tree:
141c0ade9f985f4be41f9727cb8d1116063649d5.

Without Desktop protocol provenance, the extension-only preflight inferred
it from the old extensions. It could then build the replacement bundle
only to reject it at final validation, which requires actual Desktop
provenance. Now both gates use the same rule. The base is still validated
before source resolution, the new source is checked before bundling, and
the staged installation is independently checked before publication.
Rebuilding Desktop remains the supported repair path.

196 script tests passed. The new test through portable.main reproduced
one unwanted bundle invocation before the patch and verified zero after,
a single base-manifest read, no publish, and an intact destination.
No full Portable rebuild in this pass.
