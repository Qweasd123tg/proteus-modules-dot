# Desktop settings transfer: destination-owned project pins

Conditional policy, not a repository merge. One candidate, two exact variants; choose **one** for the appropriate ordered base. Desktop `afd27a07d2e1910354bd951c8930ce8ea29b929f`, through #0262, last settings migration change #0249. Stack additionally contains the precursor 100. Production +18/−20 lines, tests +14/−1, docs +3. Both variants keep script 100755, tests/docs 100644.

## Why

* Desktop `2c2046aebdc03caa0456dd242bac8e12af931a07` (Nov 18) introduced the local-window exclusions, including sessions and recent folders. Desktop `331e524075c38d9dda612877be34a1125f9db26f` (Dec 3) added project pins only in `src/preferences.rs` and `src/ui/panels/sessions.rs`. The session-list card locally toggles its workspace path; the list orders existing local projects by membership. This is not a profile selector or a visual configuration binding. `project_pins_default_to_empty_and_survive_reopen` shows omission at zero entries, and persistence on the current device.
* Core `2887ed94c6de0b1853da2bfcf113937bfcc73945`, `docs/guides/second-pc-bootstrap.md` and Desktop `docs/usage.md` promise profiles, visual settings and bindings, not that session-list project pins will move. This patch explicitly chooses local project pins, like recent folders and session marks. This is an inference and a deliberate behavior change, not a claim that an old specification named the new field.
* Before: an export with `pinned_projects: ["/source/project"]` retained that list. When restoring with a /source → /target mapping, an existing local pin `/source/local` could be replaced with `/target/project` or simply dropped if the archive lacked the field. After: the top-level field is stripped on export. On restore, if a destination has pins, even a path with the exporter's prefix is copied as local data after relocation. A missing destination or absent field does not acquire a list from a legacy archive.
* Existing local empty arrays and explicit JSON null are copied literally, as other local fields are. This is not validation of arbitrary local data for the Rust client: null is not a Rust BTreeSet. A malformed top-level preferences document or unsupported schema keeps its existing refusal. The former private export and restore projections now share `_preferences_json`. The script CLI and archive format are unchanged; a private implementation function is not retained as an alternate API. The scripts scan found no external callers of the replaced functions. The packaged copy comes from Desktop `scripts/portable.py`.
* Only the top-level client preferences transfer policy changes. Nested unrelated keys, extension-owned documents and visual bindings keep their normal relocation policy; this does not strip all absolute paths from settings. Preflight and relocation, including duplicate destination/key errors, precede overlay. Existing archives are not rewritten.

## Verification

* Python 3.12.16: selected tests from `scripts/test_settings_migration.py` on each ordered base, 6/6 before and 7/7 after. Real isolated CLI steps on temporary invented homes for export, dry-run, local preservation, repeat/no changes, alternate directory decoder, invalid local and schema variants. Direct legacy-to-destination test covers absent file, absent field, empty list, and local list. Selected tests only.
* Python 3.12.16 and 3.13.5: `check_pins.py` runs exact `_export_data` and `relocate` with memory-backed reads on each pair. Per base and interpreter: 40 exports (32 present field removals), 880 restorations (816 intentional changes including field presence or serialized order, 48 both absent exactly identical), 40 unaffected non-preference projections, 8 export + 23 restore exceptions and two preflight key collisions identical. Local BOM read accepted by both (`json.loads(bytes)`); archive UTF-8 text BOM refusal unchanged. Locally authored values remain byte-order stable across repeated projection. No GUI, Rust, actual user backup/profile, native installer or network.
* Forward and reverse exact-hunk comparisons were verified and `git apply --check --whitespace=error` passed in both directions. Isolated non-executable copies show a 0644 vs 0755 warning only; unchanged tracked mode in the patch is 100755.

## Paths and reproduction

Generate `clean/{before,after}` and `stack/{before,after}` containing the three paths in the appropriate trees and run `python3 -IB check_pins.py`. To repeat just the selected CLI tests in a temporary synthetic environment, from the isolated `project-pins` directory run `python3 -IB check_selected.py`. The latter verifies the two script blobs per tree before starting. The deployed application and real settings directories are not inputs.

Patch SHA-256:
* `pins-clean.patch` (7,225 bytes) `2d23a271fc7aef9b28559dfe6b2b51aafd56e1d8629a9867e072adac0e2c6a02`
* `pins-stack.patch` (7,225 bytes) `b4640ecc6ef34c392a19b4e11f258d7fb3abb6605e71019fab57adcbb7bda2a6`

Input/output Git blobs:
* clean `docs/usage.md`: `097ca13dcc533d3cc4fc4b1c0c1d7988298ee1fa` → `7da0c6ce99a0b65de1f069b82c9654ba319ddbe0`
* clean `scripts/settings-migration.py`: `00d93fd8425acbe138d076e95247ad5997a376e9` → `9945062d54a161d16813af10481dae53bf69218a`
* clean `scripts/test_settings_migration.py`: `24169a76d6f981c19cdb2e4875e341c75dbca2bc` → `2707fc55c1a481da963836d08e5e26957065965d`
* stack `docs/usage.md`: `097ca13dcc533d3cc4fc4b1c0c1d7988298ee1fa` → `7da0c6ce99a0b65de1f069b82c9654ba319ddbe0`
* stack `scripts/settings-migration.py`: `4a3983bd5dfa36102ab0631801d4c25496e3d1f2` → `128efc5338076f323ffd537d56e5b1225e05f632`
* stack `scripts/test_settings_migration.py`: `c9f76a957b9c6b62f98611001148710a209f4acf` → `f8de471fc5a8c11e33aecf9c4cfc26bc54d9f84d`

Independent full Desktop Git proof: 90 current changes, 40 previous-series on the stacked variant, 1,759 entries. Final clean `cf9be0f0f9b92cdcb17b97b742c190ea9d90a59a`, stack `08fa9aeac3edf69053a19b9d2c142f0bce23d9f5`. Both chains reversed exactly. Independently repeated selected real synthetic CLI tests (6 before, 7 after) and the export/restore differential matrix on each base under both Python 3.12 and Python 3.13.
