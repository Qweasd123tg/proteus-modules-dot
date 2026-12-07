# Headless Core compatibility checkpoint for P5–P8

Eighteen published Core patches were applied together on the exact staged
Core base recorded in inputs.json. These local patch names are only aliases;
the SHA-256 per patch identifies the bytes and the exact Git tree identifies
the checked composition. The working source was restored after verification.
This is a verification checkpoint, not a duplicate source patch or a release.

Fourteen native filters passed on one Core test binary. They cover compatible
hook fallback with no redispatch, negotiated large inputs, exact child owner
shutdown and timeout, checked HTTP process close and deletion, saved outcomes
after cancellation or presentation errors, Task scheduling provenance, active
peer behavior during profile publication, and canonical HTTP send/read parity.

The peer is the pinned local CLI and the model/tools are synthetic fixtures.
The stream adapter patch was compiled in this source composition; the separate
model_process target was not run again here. The standalone rectangle and
renderer checks are separate. No Desktop/P4 run, cross-platform or live
provider validation, stock Portable or full P5–P9 acceptance is implied.
