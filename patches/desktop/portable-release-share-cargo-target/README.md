# Reuse compiler artifacts during the official Portable build

Desktop base: `80b2900c514c694345208111067547eba3a7893a`. Give just the official full Portable build step one absolute Cargo target directory. Cargo still schedules separate locked steps and decides what is reusable. No target cache is added across jobs. Local callers, release gates, renderer/fallback features, smoke, asset checks, and publish steps do not change. Build outputs live beside the bundle, outside the tarball and uploaded assets.

- Pinned offline Cargo release graphs: Core 244 and Modules 313 units, 114 matching registry compilation/build-script units by full unit signature. No cross-repository artifact reuse assumed for Desktop and Extensions profiles. Extension renderer and regular builds already use the same target. No release wall-time claim.
- Synthetic full assembly passed through all four code paths and both renderer groups before/after. Five Cargo invocations, two packager commands, 36 staged paths and manifest inputs matched. Inert failing renderer kept the same failure status and did not write release provenance. A parsed workflow comparison shows only the one step-local variable changed.
- Real offline Cargo on a tiny two-binary fixture using the actual Desktop Cargo artifact reader and Modules packager: dependency compiled again in separate targets, reported fresh from the common target. The four staged binary, manifest, and license files matched in bytes and modes, and both binaries ran. This is not a build of the official binaries or a hosted workflow run.

Применение: git am 0001-portable-release-share-cargo-target.patch
База: 80b2900c514c694345208111067547eba3a7893a
Коммит: 57b7a6b877124fe0bdf918b071440399f64f4024
Дерево: 14076f9f66d17af2d053a9945b8b140b4582e067
