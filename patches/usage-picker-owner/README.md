# Usage: one pass for turn and model picker options

Apply extensions.patch with git am at Proteus Desktop Extensions
becff33c60ad87421f096020b7a6b0d5584a9b46. Verified result tree: 51c4ce340e55053922d7cb028aadf50bfda2b477.

The Usage report owns both selectors and now gathers them in the same pass
over the unfiltered request snapshot. Removes the two separate projections;
keeps order, non-empty turn handling, exact model labels (including aliases
with slashes), and existing filters. No change to the SDK, protocol, other
extensions, or server calls.

All 19 Usage tests passed. The before/after native Usage executables
produced 11 byte-identical JSON frames for preview, page, and actions
against a loopback fixture with 2,049 requests. No time or memory claim.
