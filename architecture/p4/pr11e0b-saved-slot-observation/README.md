# P4 / E0b: Resolve a saved stock slot before ordinary Open

The matched private owner observer now supports the ten-digit stock
basename and an optional independently known session UUID. When no UUID
is supplied, it verifies only the current occupant of the exact slot.
It does not identify a former occupant after reuse. The existing opaque
locator request and normal stock v2 are unchanged.

The storage worker derives the slot only inside its trusted configured
stock root and encoded workspace. It verifies existing physical metadata,
incarnation and current owner under the existing slot lease, with no
normal Open, latest lookup, or arbitrary request path. The selected UUID
is checked when supplied. This observation does not authorize a writer.

The actual native worker passed the legacy/committed checks on JSONL and
SQLite, via original locator, saved slot plus matching UUID, and saved
slot alone. A different known UUID in the same workspace was refused.
The synthetic changed-profile checks and ordinary v2 sibling Open remained
correct, and the donor/control bytes stayed unchanged.

Apply [the Core patch](patches/01-core-saved-slot-selector.patch) after E0a
Core `7e9f1c737066341f799c0c5a69ce9e8f79b74590` and
[the Modules patch](patches/02-modules-exact-slot-observation.patch) after
E0a Modules `e82b58cb05b9ecd18deb38fd3cc1876f05a6e533`. Build the exact
matched worker and fixture with `private-owner-resolution`, using the
coordinated lock and same exact Core path dependencies. Run the
[controller](checks/check-e0b.py) with the two exact native pins in the
[receipt](checks/native-check.json).

This is a worker test only; ordinary Core/CLI and Desktop do not yet call
this route. No AppConfig, model invocation, continuing write or graphical
restore was tested.
