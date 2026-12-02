# Context Pack: let Codex own the diff it assembles

Apply modules.patch with git am at Proteus Modules
b0c70affb93bcb8cce5bfdf27e4c8a3d1f70dc88.
Verified result tree: c965e97836886d4d7e039903826ae93145d1ac16.

Only Codex's context profile assembles this diff. Its collector and
truncation now live together, with no formatting dependency on the
workspace-file reader. The assembled buffer moves into the result
without cloning when it fits; truncation preserves the UTF-8 boundary
and the exact omitted-byte note. Git command selection, output limits,
guards, deadlines, and the worker protocol are unchanged.

34 Context Pack tests passed. Actual v3 workers produced byte-identical
initialize/build responses for a fixture with staged and unstaged
changes at four budgets: 0, 37, 128 and 16000 bytes. No latency or
process-memory claim.
