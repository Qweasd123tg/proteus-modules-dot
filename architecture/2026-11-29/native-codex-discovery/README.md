# Desktop: Codex executable discovery belongs to its native driver

Base: `Proteus-harness/Proteus-desktop@70300f9db00670580e8d1f206ed2b4693500143a`.
Standalone patch: `git apply --check --whitespace=error desktop.patch && git apply desktop.patch`.

## Removed
- Python executable-discovery helper, both imports, and the generated environment handoff. Portable Desktop updates remove the obsolete helper from the staged copy, not the original bundle.
- The UI startup helper that the deferred driver imported. Both early restore and deferred creation now ask `CodexService::spawn_installed`. A Proteus-only launch does not perform Codex discovery.

## Retained
- Nonempty explicit override, even if unavailable; otherwise on Unix: PATH, configured npm prefix, home install locations, Linux ChatGPT app fallback. No environment or PATH mutations in the resolver. The native driver resolves relative search entries against the Desktop process directory, before the Codex subprocess changes workspace. For `scripts/run.py`, this is the checkout passed to Cargo; previously its Python probe used the runner's calling directory. Use an absolute PATH entry or explicit executable to select a CLI outside that checkout.
- Proxy setup, Codex app-server process and protocol, launch/error semantics, and deterministic explicit launches for tests. This is the optional Codex Desktop driver, not the Proteus model adapter.
- No new third-party dependencies and no runtime performance claim. The gain is one fewer shipped helper and one owner of executable selection.

## Verification
The synthetic native tests cover a resolved executable and symlink launching from another directory, installer precedence and executable filtering, empty PATH vs empty PATH entries, non-UTF-8 path bytes, and explicit/npm environment precedence in separate processes. Release tests check that the launcher preserves explicit selection and proxy behavior without computing an override and that Desktop updates remove the old helper without mutating the base bundle.
