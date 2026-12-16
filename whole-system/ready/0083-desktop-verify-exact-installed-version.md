# Installed release smoke checks the same version field as the installer

Release-series patch: `0083-desktop-verify-exact-installed-version.patch`,
SHA-256 `0e6fca043d4d6ce36fc712e08b6d67cd5fcf12ab72a846643aad2c749c6b161d`.
Exact base **`2b2411192b36b5d07f2cadb8571268b3ca26a217`** (after #76),
result `0703664afffa280f5d0390a1544721b19db8bb39`. Applied to a separate
full Git index with whitespace checks and reversed to the original tree.
Use this form in the shared series. `distribution-installed-version.patch`
is the equivalent standalone form against Desktop `8814d334`, not another
patch to apply on top.

Previously the installer's staging validation compared the version field
exactly, but the smoke of the selected, installed Core/Desktop commands
only searched for a substring. A version such as 0.2.10 thus satisfied
the smoke for 0.2.1. Portable smoke maintained a third parser for the same
field. All three now share `reports_version` from the already standalone
installer. Relocated Portable still selects its first output line before
comparison. Version grammar, checksum/provenance, arch/platform selection,
TUI's independent version and release workflow are unchanged.
Product scripts +12/−7; the series adds one test with two actual local
installer/active-launcher cases (+32/−1 tests).

Verification (CPython 3.12.16 and 3.13.5):

- The standalone selected suite was 151/151 before and 152/152 after. On
  the exact series tree the corresponding suite was 160/160 before and
  161/161 after.
- In two local mini-builds, the ordinary staging binaries reported the
  manifest version but the activated command reported a higher final
  digit. The old smoke accepted both; the new smoke reports `Core version
  mismatch` for CLI and `Desktop version mismatch` for Full. Fixtures use
  local shell stubs and real install/activate paths; the series variant
  also goes through the two-pass splitter and an ordinary module catalog.
- Six normal local Full/CLI smoke installs per side, Python and baseline
  passed including an independent TUI fixture version, a prerelease and
  versions ending in different digits. 288 first-line Portable version
  comparisons per side were unchanged.

Logs: `installed-version-series-verify.log`,
`installed-version-series-{before,after,red}-python*.log` and
`installed-version-series-ordinary-*-python*.log`. No native app build,
external CI run, publication, or actual user installation.
