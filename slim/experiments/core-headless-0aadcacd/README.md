# Core headless build experiment (not a ready simplification)

Headless mode removes terminal-only dependencies when building only Core with default features off. Default graph unchanged; a workspace build still includes TUI. Normal worker dependency graphs unchanged. On the two pinned revisions in summary.json, normal+build dependency graph (including root) 224 → 197 packages, compiler artifact packages 222 → 195, stripped CLI **test** ELF 73,005,296 → 68,690,008 bytes. This is not a release binary size, build latency or product RAM result. The patch adds 15 lines, so it does not count toward the source reduction campaign.

See summary.json for the exact build, PTY and managed HTTP checks, including local fake-model allow/deny/invalid after restart.
