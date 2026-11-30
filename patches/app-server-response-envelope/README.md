# Core: share the HTTP and stdio response envelope

Core base: `9086414315e74c24fa576024025bf16255ade7a1`.

Before: HTTP built the `StdioOutput::Response` envelope inside its commands
module. HTTP lifecycle, queue edits, and SSE error handling depended on that
module or its re-export. Stdio built the same envelope again before sending it.

After: the existing app-server module owns the private result-to-envelope
conversion. Those callers use it directly; stdio still owns its async send.
No new module or public API. Wire fields, chained error formatting, routes,
admission, authorization, and the queue payload are unchanged.

Apply with `git apply --check core.patch` then `git apply core.patch`.
With Dot #1142, apply the second patch with `git apply --3way` after
committing the first; both orders produce the same tree.

To reproduce the native stdio comparison:
`python verify-stdio.py OLD_CORE NEW_CORE REFERENCE_WORKER SESSION_STORAGE_WORKER`.
The script uses a fake model, sends no prompts, and stores only under a temporary
home. See `receipt.json` for checks and scope. No performance claim.
