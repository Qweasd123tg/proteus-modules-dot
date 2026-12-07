# P5: cancel while the first before_tool hook is running

Real headless Core, native JSONL storage, and two ordered hook exports in the upstream Node Hook/v8 example process. A closed Workflow/v23 issues one ordinary host.tools.execute_batch call to a Tool/v7 that exclusively creates one fixed file in its synthetic workspace. Its policy allows exactly that call. A reference fake model supplies a profile binding; the workflow never asks it for a completion. No Desktop, real user files, WAN, production code changes or new permissions.

| Exact scenario | Observed markers, in order | Durable terminal records | Durable tool results |
|---|---|---|---:|
| No interruption | first, second, effect | one success | 1 |
| Addressed HTTP cancel after the first hook enters and before its barrier releases | first only; no effect file | one canceled, no output | 0 |

Both cases ran through ordinary loopback HTTP admission, not a directly canceled test token. We waited for the first hook's on-disk marker before requesting cancellation. The requested (as opposed to executed) tool call is still in the canceled journal. For each case we shut down the writer, started a fresh Core, opened the same turn with /analysis, then compared the unchanged journal bytes and checked for late marker writes. This demonstrates cancellation at this boundary, not rollback of an already-executed effect, SQLite behavior, or complete P5 acceptance.

Reproduction (four binaries are prebuilt and SHA-pinned; see native.json). The Core candidate tree is df224f14a01ac24aaa480e3d6ebd897963753366; its CLI build receipt is checked. Core source can be a bare repository containing that tree. The helper and three Hook/v8 SDK source blobs are SHA-verified and copied into each synthetic fixture directory. Run on Linux with Python 3.11+, under a fresh writable directory with at least 2 GiB free on its mount and /tmp. The script binds only to localhost and uses an ephemeral port plus bearer authentication. It does not build binaries.

```sh
python3 -B check.py --core-source /path/to/core-source \
  --build-receipt /path/to/build-verification.json --cli /path/to/proteus \
  --reference /path/to/proteus-reference-module --storage /path/to/proteus-session-storage-module \
  --node /path/to/node --scratch /path/to/new-case-dir
```
