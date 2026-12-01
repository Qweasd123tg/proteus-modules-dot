# Extensions: reuse the selected program from each manifest

Extensions base `0e23516704766f4eeed6b881172f91ef7ebafec7`.

The bundle planner used to check the command to select a Cargo package, then
open and decode the same manifest to find the placement path. It now retains
the selected command for both fresh artifact selection and --no-build.
No change to the individual ZIP pipeline, Cargo artifact checks, split renderer
builds, fallback target resolution, or manifest files copied into a bundle.

Apply with `git apply --check extensions.patch && git apply extensions.patch`.
The added test observes reads in both modes and checks the same placement path.
47 focused Python tests passed (the new witness, renderer failure, and selected
package suite). The real build bundled all 14 packages, and their wire tests
checked 265 messages. Old and new bundle trees matched for 96 paths each by
file type, permissions and SHA-256, both with Cargo and with --no-build;
both scripts used the same source checkout and Cargo target. No timing claim.
