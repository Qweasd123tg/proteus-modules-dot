# Portable: apply the two startup checks as a single patch

Use this patch INSTEAD of Desktop patches #1265 and #1271; do not
stack it on top of either. #1269 can still be applied independently.

Apply desktop.patch with git am at Proteus Desktop
9bcadaea6d3b9572d790a5421522bf942f9dce99.
Verified result tree: c80ef601f52338d803c69d25b3b3e29d5bf18b46.

Both originals edit adjacent lines in portable.py, so stacking their
mail patches can conflict. The combined patch keeps both changes: base
validation remains first, the limiter runs before source resolution,
and extension-only updates require the shipped Desktop's protocol
provenance before bundling. Final staged validation remains independent.

Clean git am verified, including clean composition with #1269
(combined tree a1dec5e36094627c5aaf9a1d58e7c221ba97c96e).
All 197 Desktop script tests passed on that tree. No full build.
