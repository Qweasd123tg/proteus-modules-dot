# Stock Portable preflight: bundled workers, not host fallback

Patch pinned to Desktop `85bfbe765abe8c43f08b4ad76935e7a767fe5012`. Original `scripts/smoke_portable.py` git blob `a6bfa00bee7636549beee9b9993189e326757589`. All six config fixture files are exact blobs from the Desktop-pinned Core `52222101f566875c8ca102a522130fa172d3bede` (not another current Core checkout). Source comparison using TOML/AST proved the new inventory is exactly the 16 distinct worker commands declared by the pinned restricted profile, its five includes, and stock smoke's inline script-hook component.

The existing smoke now uses pinned Core `inspect plan --format json` (schema 4; `components[].command`) before `doctor`, using the same existing synthetic profile. The actual CLI already validates the assembly before exiting the inspect command. Each known package-owned command must resolve via the existing smoke PATH to the relocated `bin`, and the file's resolved target must remain inside it. Missing worker, host fallback or outward link fails. Unrelated system/helper lookup is unchanged: no replacement PATH, no profile/env rewrite, no provider credentials. Report adds relative packaged paths, still bound to the original archive SHA by existing smoke/report logic.

From the patched Desktop checkout run:

```sh
python3 -I -B -m unittest discover -s scripts -p 'test_release_smoke_closure.py'
```

Positive: packaged workers win and no need to bundle system Python. Negatives: missing packaged model worker cannot fall back to a same-name executable marker in a separate test directory, and a staged link to that marker is rejected. The empty markers contain no program and are never launched. The release gate already discovers `test_release*.py`.

Three Python unit tests passed (see path-resolution-unit.log). Source checks:
exact hashes, profile inventory parity, AST parse, ordering before doctor,
and patch applicability. No real Portable archive was extracted or started.
This is command-resolution preflight evidence, not proof of actual runtime
child identity, a complete package or PR-22 release acceptance.
