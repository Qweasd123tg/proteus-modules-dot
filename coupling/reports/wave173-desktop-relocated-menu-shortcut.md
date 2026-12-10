# W173 — Exercise the menu installer shipped in the relocated Portable

Desktop base `97b0cf76ef8d664cb888bf399030db1a493a71ac`; Dot dedup head `868f3411ff351392ada24a2ebd27ade2323315bc`. One patch, one file: the archive smoke itself. No production changes, new runtime dependencies or duplicate unit test for the source shell script.

**Gap.** Checkout tests already cover the installer's behavior, but the nine relocated-archive checks never invoked the delivered `install-shortcut`. They could all pass if the tarball dropped the menu icon or even the installer itself. A user would only find out when adding Proteus to their application menu.

**Patch.** The release probe invokes the extracted installer in the existing private HOME/XDG, now isolating the XDG cache as well. It checks the menu entry's relocation-specific TryExec and Icon ID, the byte identity of the nonempty SVG actually installed, and removal of both files via the delivered `--remove`. The probe never opens a desktop menu/window. Previous version, notice, wire, workflow and HTTP checks remain.

**Results.**
- Real gzip/tar extraction, real stock shell installer and core filesystem tools in temporary XDG directories; optional desktop-cache utilities excluded from the fixture PATH. Real ELF/build-ID inspection. Product/extension commands, model/HTTP and readiness were inert stand-ins. Through the real `probe(archive, extensions)` entry point, a healthy archive passed the old nine and the new ten checks.
- Removing the installer, changing it to non-executable, losing its SVG, writing the wrong TryExec, writing a different icon, or silently skipping removal all received a passing smoke result before (6/6 false greens), none after (0/6). Same outcomes stacked with #0529, #0654, #0681, #0686, #0748, #0758, #0767, #0788.
- `PYTHONPATH=scripts python3 -m unittest test_release test_release_smoke_report test_release_shortcut test_release_assets_metadata`: 40/40 base/standalone, 45/45 stacked. `git diff --check` and clean-index `git apply --check` passed.
- This validates the delivery path, not a historical release incident. No GUI launch, real provider or full Native/Portable build; no CPU/RAM/speed claim.
