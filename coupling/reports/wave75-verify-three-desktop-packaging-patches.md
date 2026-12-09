# Wave 75 — #0319–#0321 together on Desktop

Verified `Proteus-harness/Proteus-desktop@f4c129e9fefeb143a3ff568445f532fd6d0ec19b` with raw patches from `Qweasd123tg/proteus-modules-dot@31e190d722ebd7f584ed5665709b2a0beb285cf3`. One isolated Linux checkout, 21 exact upstream blobs with their Git modes, and separately checked patch blob SHA and length. No production source edits beyond applying the three already published patches for the run.

| Dot patch | Git blob | Raw SHA-256 |
| --- | --- | --- |
| #0319 | `e0132077b769cb71261a3c02686c303b2c337020` | `8a34b71fa8b78dfaca05fb0dfa576e7674d703ba7ba4ed8ccef9b045c5325734` |
| #0320, corrected 100755 | `e3f3d9fb8839fbf54cc5c1458543b814aada746b` | `8be06c7441d0cf12a195d3d162f4bb54014df92b1a96e25d074c28264b06eda8` |
| #0321 | `e175aab2b21a1f10ba103b21f19789cb14517f4b` | `65f41a3296a08765cc8725fb28bd12276d93e49b6851f300342cefe6cf092972` |

| Stock suite | Exact base | Combined |
| --- | ---: | ---: |
| `test_release_tracked_sources` | 2 | 3 |
| `test_release_runner_selection` | 26 | 28 |
| `test_release.MetadataTests` | 3 | 4 |
| `test_release_cargo_binary` | 44 | 44 |
| **All passed** | **75** | **79** |

Strict `git apply --check --index --whitespace=error`, then actual apply, passed for each patch without stderr. Thin trees after each step:
`1748dbd0222af115843c3af2350b077391fd6c3d`
→ `633c22eafdefdc2dd94205f95bce0a192c30fee0`
→ `28e251a5b81367ee8e349a3a7e556e50b5293f46`
→ `712c9e31eeb1fcfe80fa2644254e47e06fcdaab4`.
Strict reverse visited the exact same trees in reverse order and restored a byte-identical staged file inventory with a clean working tree. Patched `scripts/test.py` had blob `6350f1609c8eb6777e4d928db83cfa7731725305` in mode `100755`; it was executable on disk before, during and after.

## Reuse

From a disposable clean checkout at the Desktop base, export the three raw files from the exact Dot ref above. No sibling Core, Modules or Extensions checkouts, system SDK, Node, Cargo, Zig, C compiler, X11 or Wayland required for these four suites. For the minimal fixture instead of a full Desktop checkout, use the same committed `repositories.json` and these scripts at their Git modes:

```text
_fixture_source.py cargo_binary.py component_names.py desktop_toolchain.py limits.py
portable.py portable_modules.py portable_state.py release.py release_metadata.py
release_symbols.py runtime_paths.py smoke_portable.py sources.py storage_compatibility.py
test.py test_release.py test_release_cargo_binary.py test_release_runner_selection.py
test_release_tracked_sources.py
```

On Linux, set `h` and `t` to fresh absolute temporary directories and run from `scripts/` first on baseline and again after applying #0319 → #0320 → #0321. Reverse the three in descending order with the same check/apply flags and `-R`, and compare `git write-tree` plus `git ls-files --stage` before and after. Keep `/usr/bin/git` available for synthetic local Git fixtures:

```sh
env -i PATH=/usr/bin:/bin HOME="$h" TMPDIR="$t" LC_ALL=C.UTF-8 PYTHONDONTWRITEBYTECODE=1 \
  python3 -m unittest -v test_release_tracked_sources test_release_runner_selection \
  test_release.MetadataTests test_release_cargo_binary
```

Actual process scope was Git 2.47.3 with local inert fixture repos and CPython 3.13.5; Cargo/SDK activity was mocked at the Python process boundary. No network in tests, no actual Cargo, SDK binary, CI, install or Portable assembly ran. Counts are not a full Desktop or release suite and no timing improvement is inferred.
