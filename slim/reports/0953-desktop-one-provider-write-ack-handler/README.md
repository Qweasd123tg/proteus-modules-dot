# ARCH195 · One provider-write receipt owner

**Ready, narrowly verified.** Registration and removal previously had separate
receipt methods, each invoking the same catalog/profile reconciliation and
issuing the same post-reconciliation notification. They now feed one private
SettingsView completion method. This removes **16 production lines / 332 source
bytes** (+29/−45), replaces two receipt owners with one, and only updates five
call sites in existing GPUI tests (+5/−5, no byte change). It does not add an
extension point or change a public API.

## Contract

- Write initiation, role/permission and busy guards, registration/removal
  requests, deletion-confirmation dialog, async dispatch, submitted revision, and
  captured draft baseline are unchanged. Each operation still enters the same
  catalog reconciler once with `ProfileChange::Connection` and its own message.
- A successful registration closes the creation form after reconciliation,
  saved event and notifications. A refusal updates an existing creation form's
  error before the shared catalog error path; it does not close the form.
- A successful removal with a different edit revision drops only the named
  `model` configuration and text/raw-JSON editors before reconciling against the
  accepted snapshot. Other providers, other slots, and draft edits remain
  distinct. Same-revision removal still follows normal baseline acceptance;
  refusal does not clear buffers or the saved baseline.
- Existing provider/model selectors and unsaved versus acknowledged state are
  not unified. This is only a single receipt owner.

## Pinned source and rollback

| Route | Before tree | After tree |
| --- | --- | --- |
| Current Desktop `584a72fd5e955e40582f36ab64ba06b1f34be484` | `414c38af7f9c92fd840ee097025109b4b7b7e8f1` | `d7ffc11602cbe2634715c8b2f9756a7f28826ca8` |
| Archived stack through #0947, Dot `ad410f1220ad31d918e389c0051131dab04fe18b` | `6f906b7f7eb70efb71dc30658c1122d44f3f8f5c` | `8d8633fed534c4847214c7bae2dc372b7015e9b7` |
| Clean Desktop `8814d334d39484e34da734d324d1e34ff415cc53`, before #0697 | `b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64` | `f21e92bfc3d0109de95a2a069bd310a11d4c75cc` |

Main patch SHA-256:
`9fb640f55f64d909908b430ac09f7dc43f60b3f1c84bde65cbbeed9fce944856`.
Clean historical alternate SHA-256:
`27e190214159eeaf067c1111431dc3f723021c758a2ef25125bb146c44324f58`.
The alternate only adapts call sites to the pre-#0697 async boilerplate. All
three routes passed strict forward and reverse application; the 120 prior
archived Desktop patches were also reversed to the complete original tree.
The optional R18 correction commutes in either order and this patch does
not change the R18 file. Formatting passed on both touched files in all six
source variants. The current Desktop manifest changed only repository pins
relative to `79d69648`; it was otherwise left intact.

## Evidence and limits

A focused Rust 1.100.1 fixture compiled the exact receipt methods, catalog
finalizer, profile acceptance, Draft/rebase/remapping code, and editor revision
logic from both sides with real Core protocol DTOs. It ran **8/8 tests in each
of four compiled variants** (32/32 total: three existing registration tests,
four targeted receipt assertions, one trace test). Seven fixture files are
byte-identical between the corresponding latest and archive sides, so archive
results reuse those two compilations, not an invented second run.

**1,536 records per variant** cover operation and ID, successful and refused
ACKs, equal/unequal and wrapping revision comparisons, edits to configuration,
raw text/JSON, models and MCP, four remote shapes and present/absent creation
form. The serialized accepted snapshot, draft delta, error/callback order,
controller identities in the fixture, and visible notification sequence produce
the same trace SHA-256 on all four:
`92f1b4cc0f70e35e65016218f1b3d3c12591866bbe990225dd2cdb9e006dd5ab`.

Normalized initiation sources and the catalog finalizer are identical within
each pair. Fixture GUI components stand in for GPUI, the async transport,
supplemental editor buffers, and catalog refresh effects; the actual request
submission, dialog/render loop, full Cargo build, and five GPUI tests were not
run. No app memory, latency, or live backend claim. Warm contract artifacts
were reused; all relevant protocol source files checked byte-identical against
the currently pinned Core.

Reproduction sources: `make.py`, `host.rs`, `flags.sh`, `run.sh`. The runner
accepts a case root containing the six trees' extracted source files and
supports `PROTEUS_RUST_ENV` and `PROTEUS_TEST_RLIB_ROOT` overrides. Evidence
ledgers: `treecheck.log`, `optional.log`, `source.log`, `fixtures.log`,
`environment.log`, `run.log`.
