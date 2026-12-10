# Portable shortcut installer: distinguish help/invalid arguments from a request to change files

Desktop `97b0cf76ef8d664cb888bf399030db1a493a71ac`; Dot `dc5b14788c3ed328b6628b8a91009b1128e490a6`. One patch, also applies after #0681 (which handles percent signs inside the launched executable path).

**Observed.** Asking the shipped shell installer for help installed a shortcut. With an existing customized menu entry it overwrote the entry and icon. A typo such as `--uninstall` also installed it; `--remove extra` removed both files. All reported success. This was the real script relocated alongside an inert SVG under a private temporary XDG directory, not a shell simulation or the user's desktop.

**Change.** Validate the entire argument list before resolving paths or consulting the environment. No arguments still install; a single `--remove` still removes. Standalone `-h`/`--help` prints usage to stdout (exit 0); all other combinations print usage to stderr (exit 2), with no filesystem changes. Existing valid operations, shortcut contents and file paths are unchanged.

**Verification.** Five argument forms in two independent starting states (not installed or customized): observed unintended file changes fell from **9/10 to 0/10**. Valid install → remove passed on both versions; with the same relocation path the installed entry and icon were byte-identical. Help and bad arguments were also handled with HOME unset and an empty tool search path. In `scripts`, `python -m unittest test_release_shortcut test_release_runtime_paths test_portable_serialization`: **54/54** standalone, **55/55** after #0681. `sh -n`, `git diff --check` and clean patch application passed. No GUI/host menu, whole distribution or performance benchmark was run.
