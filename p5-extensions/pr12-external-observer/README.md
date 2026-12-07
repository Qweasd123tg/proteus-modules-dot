# P5 / PR12: an observer installed outside Core

`settled.mjs` adds one subscriber to the existing notification `turn_settled`. It reports only the terminal status on its existing diagnostic stream. It does not inspect the conversation, change a result or call the model/tools. No Core changes, new permissions, hook ABI or publish/merge to a component repository.

`verify.py` creates two temporary synthetic profiles from the shipped one-component example (fake model, reference component, ordinary JSONL storage, same permission mode). For the enabled case **only** it installs an external process component, its entry, and a subscription. The existing Core CLI parses the on-disk config. Its native `inspect plan --format json` must list one hook and its actual component owner only when enabled, and inspection must not start the worker. Both new native CLI processes run the same actual synthetic chat. A test-only launcher taps SDK worker stderr; there must be zero status notifications off, exactly one success on, and the entire CLI stdout must match. No network service, user profile, desktop or live model.

Run from this directory (Python 3.11+, Node; provide actual binaries):
```sh
python3 -B verify.py /path/to/Proteus-core /path/to/proteus /path/to/proteus-reference-module /path/to/proteus-session-storage-module
```

Verified using Node v24.22.3, and the unmodified hook SDK from Core `339d1582ac9b197b5c83e000545daf628b0e1bef` (hook-process tree `fdaf6c57d66248025821097813e7c6dd62028d3d`; profile blob `0ab2d1190e9a9a1c7be98ba8726058a089c8da03`). Binary SHA-256s:
- Core: `f8c73546e7bd5803c88ceea743fb060b95d8f0c4dba94ecf691445fba110d1e3` (prebuilt experimental tree `734fb07354933d2e0393c3b494ac2a92f4b57498`, no new build or P5 subscription-table binary claimed).
- Reference component: `2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c`.
- Ordinary storage: `9009daf701a26b1268f14de3fafc283725f29fb02129bb9e2aefce78a97b6199` (Modules tree `514a470985cd13473e3a8b7d5d915c087f1f8f01`).

This is the PR12 **consumer** case. Adding an observer to an existing event is not the same as defining a new typed event as an external domain owner. The latter is still missing; this does not close PR12, test any data transformation, or prove there is no serialization cost on an inactive path.
