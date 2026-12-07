# PR20: checked package path replacement and explicit disable

Two **same-byte** copies of the external Rust example are staged by normal metadata validation. Authenticated Core accepts the current typed replacement only when the expected old path matches. A stale request returns HTTP 400 without persisting any profile or journal change. Normal permissions, model, selected tool and module config are unchanged by the replacement.

The isolated fixture cleanly shuts down Core, removes only the old copy created inside its own temporary directory, and opens the same session with the new path. A second ordinary `/send` reaches the actual external worker. Explicitly disabling the tool subsequently removes it from model input, but both prior recorded results remain cold-readable. No Desktop, different-version/schema migration, uninstall mechanism or privileged actions. The original binary is not removed.

Tested with Core `d67a8c96234f7a3e2e3fb80a8f7137bcaecb1df9c695c4559243a2ca3b17b084` and worker `79af835ab625ec2e38c7520151a9f23f7df0b12f0f4c79caa1af1cf4eef1f6d5`. See [result](native-result.json). Reproduce on the same native artifacts:

```sh
python3 -B lifecycle-proof/check.py --package geometry-package \
  --core CORE_CLI --core-source CORE_SOURCE --reference REFERENCE_MODULE --storage STORAGE_MODULE
```
