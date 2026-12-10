# W188 · Do not truncate a working menu shortcut on a failed reinstall

Desktop `97b0cf76ef8d664cb888bf399030db1a493a71ac`; dedup Dot `e9d3a036baf1da1587dbeca683b3925419f4b31c`. The Linux Portable shortcut installer used to copy the SVG directly over the installed icon, then redirect the desktop entry straight to its final path. Both writes could damage a good previous installation before reporting failure.

Write both files completely in private temporary directories beside the respective final destinations. Keep existing file permission bits and preserve symbolic links by publishing to the resolved targets. Rename each completed file only after both writes and mode setup have succeeded. The exact desktop entry, application ID, default arguments, icon name, optional cache-refresh commands and uninstall path are unchanged.

**Real shell and coreutils, isolated XDG directory.** The previous desktop entry and icon were 218 and 183 bytes. A 100-byte per-file quota (`RLIMIT_FSIZE`) interrupted two normal writes:
* During icon copy, stock returned failure with the old icon truncated to 100 bytes. During desktop-entry writing, stock returned failure with the old entry truncated to 100 bytes and the old icon already replaced.
* Patched returned failure in both cases, with **both prior files byte-for-byte intact** and no staging directories left. Same result with the existing installer patches stacked.
* Successful reinstall through user-owned symlinks preserved both links, their targets' 0640/0600 modes, entry bytes and updated SVG bytes. Native GLib `gio launch` invoked an inert executable with zero injected arguments, both for an ordinary path with spaces and the stacked #0681 literal-percent case. No real desktop session or existing user menu changed.
* Guarantee: write/size-limit failures during staging cannot damage either existing output; each final same-directory rename is atomic. The two publication names are **not one transaction**. An injected failure on the second rename retained the old intact entry and new complete icon, returned nonzero and left no staging debris. A hard kill can leave a temporary directory. As with any atomic file replacement, open descriptors/hard links continue to refer to the old inode. No claim about crash durability after power loss.

25/25 native installer/report/settings tests passed standalone. 29/29 on #0681, #0758, #0794, #0829, including the relocated-settings checks. Shell syntax, whitespace and clean/stacked patch application verified; no Cargo rebuild or full release smoke.
