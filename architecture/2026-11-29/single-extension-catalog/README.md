# Desktop: one catalog record for each loaded extension revision

Desktop source base: `70300f9db00670580e8d1f206ed2b4693500143a` in `Proteus-harness/Proteus-desktop`.

Apply **one** variant:
- After [#1041](https://github.com/Qweasd123tg/proteus-modules-dot/pull/1041) alone: `desktop-single-extension-catalog-after-1041.patch`.
- After [#1033](https://github.com/Qweasd123tg/proteus-modules-dot/pull/1033) and the corresponding #1041 variant: `desktop-single-extension-catalog-after-1033-1041.patch`.

Check before applying: `git apply --check --whitespace=error <selected-patch>`.

## What changes

Previously the scan retained `Installed`, a separate UI `Manifest`, and per-surface mirrors. Selection for languages and formats, badge metadata, and layout fingerprints could also look up the same package again after getting the selected catalog entry. The repeated lookup could observe a different revision.

Now the loaded catalog keeps pointers to the existing immutable `Installed` records. Settings, documents, panels, activity, badges and content borrow metadata from that record. Content claims, preview badge fields and layout fingerprints use the selected record directly. The lookup still uses the user's order and respects disabled packages. Metadata is not an authority to start a process.

The scan still retains old records for open views and keeps pointer identity when file and manifest revision are unchanged. Package validation and fallback, on-disk schema, wire, process lifecycle, host permissions, settings/preview isolation and independent presence-only scanning remain intact. No performance measurement was made.

## Checks

Both native test variants use the current bundled Extensions fixtures. The new regression holds an ordered snapshot across a revision change: the selected snapshot retains the previous claimant and the next snapshot picks the new first available claimant, for both language and media type. It also checks pointer reuse for an unchanged package, replacement for a changed one and disabled-claimant fallback. Existing malformed-override, document and runtime tests passed; the badge stack additionally exercises retention when changing strips.
