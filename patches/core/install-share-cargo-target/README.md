# Core installer: one Cargo target directory

Base: Core `5f47abc619b0086c0a09ab52d82eb2e65f59977a`.

## What changes

`install.sh` already builds Core into a caller-selected target and resolves it to an absolute path. Keep that path for the Modules packaging subprocess, even after its working directory changes. Neither the two independent `--locked` builds, package roots and features, Node setup, staged publication, nor rollback change. Cargo still owns locking and freshness. No new options are imposed on older Modules overrides.

Default installs previously used separate target directories; a caller-supplied relative environment value also changed meaning on entering the Modules checkout. This does not move or remove old artifacts. The first use of the common directory may need to rebuild work warmed in the old separate directory.

## Evidence

* Core installer staging: 4 baseline checks and 5 patched checks with inert Cargo and Node. The added caller-relative path with a space/symlink passes after the change and fails before it, with stage/failure behavior covered by existing cases. All 7 module path checks pass.
* Actual offline release unit graphs on Core `5f47abc` and local Modules override `f7e3f0b`: 244 and 313 units respectively; 114 registry units have matching package, target, profile, feature, platform, mode and transitive unit signatures. These are reuse opportunities, not a count of all cached steps that Cargo will necessarily mark fresh. Root executable names are disjoint. Core's older pinned Modules default was not part of this graph comparison.
* An actual isolated, offline Cargo release build with two distinct binaries and the same registry dependency marks that dependency fresh only when the second build uses the first target directory. Both binaries produce the same output. No real Proteus release build, npm install, or installer wall-time result is claimed.

Применение: git am 0001-install-share-cargo-target.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: 35a997a4e48a00ebfdc30ef603d6b56c74f746d3
Дерево: 046dab8929bbf85f8d58f612a526b38ca5580eac
