# ARCH164 · Core examples: one request-only predicate

Core `ef797c48ce4b10e39b821d90f50b45593b26ff4d`, Dot `d8892bdb8c7c2d5f2502b3d021988eda49c50e74`. Candidate only; no change to original checkout or remote.

The Python suffix hook and workflow checkpoint independently classified ephemeral context the same way: at least one part and every scope is `request`, independent of role or name. Put that rule in `canonical_messages.request_scopes_only` and keep the two callers' independently owned inputs/accessors:

- The suffix hook continues to validate the original and candidate message lists before classification, using its original strict key access.
- Checkpoint adoption continues to treat missing or empty parts as no request context, to leave a no-revision acknowledgement alone, and to prepend exactly the retained request-only messages to accepted conversation messages in the original order.

A mixed-scope message stays in the conversation, as before. No change to component contracts, runtime authority, stored history, configuration, model choice or persistence. **+20/−6** example lines; this unifies one semantic rule, not a source-size or performance claim. Retaining the old private compactor adapter keeps the #0735 stack compatible, and makes strict/tolerant extraction explicit. The new helper lives beside the existing shared Python example runtime; standalone copies of the example should keep both.

## Native tests

Four exactly extracted trees (stock/candidate both clean and through #0766) verified in forward and reverse experiment order:

- `scope_probe.py`: **1,936** canonical message cases, **3,872** accepted-revision checks, **1,936** no-op checks, 7 legacy missing/empty parts witnesses, 9 expected checkpoint errors, and 2 private strict-key errors. Independent oracle checks selected context identities, original order and no mutation. Exact receipt `31099f4a41b76ba345a31da9264d0b0d440d13901465a749b227cf467bf11012`.
- **Actual Python suffix worker stdio**: reuse the independent ARCH158 suffix oracle, 3,534 ordinary BeforeContext cases, 132 ordering/non-context cases and 6 unknown methods; 6 accepted configurations and 16 expected initialization refusals. Exact wire receipt `18f7b3583d0d2eb3d11c7125c81db6877d710f1d1c147fbe3fb5a4f1008215e0`.
- **Actual Python workflow stdio**: reuse the ARCH159 callback fixture with mixed-scope, empty and named context messages added to the conversation input. It checks checkpoint adoption and the next model request's canonical transcript. **136** workflows (120 completed/16 expected errors), 3,193 callbacks, 315 checkpoints and 335 inert tool results. The same wire receipt after first-use normalization of UUIDv4 non-determinism: `1f6a13d3bdf5d0979ce4b8807bc529d9158834bba9cb2cfecae5b41bab103843`.
- A disposable first-part-only mutation is caught both by the direct oracle and by the actual workflow fixture when it would duplicate a mixed-scope conversation row.

The workflow uses a simulated local host, model, and tool responses. No full Cargo or application build, real durable journal, live providers, or GUI exercised.

```sh
for side in stock chosen stack-stock stack-chosen; do
    python3 -B scope_probe.py "$side"
    python3 -B reused.py "$side" suffix
    python3 -B reused.py "$side" workflow
done
```

## Exact tree proof

`verify.py` verifies every preceding patch against the pinned Dot SHA, then checks both candidate orders, whitespace, recorded modes/blob bytes and reverse application with a temporary index. Twenty-two logged tree pairs. The 59-change series includes #0726, #0729, #0735, #0741, #0747, #0755, #0762 and #0766; #0631 excluded, #0693 uses the #0682-compatible variant. Optional H/B/O fixes remain optional.

| Core variant | Before tree | With candidate |
|---|---|---|
| Stock | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `442c42f6944ae4cf3b21ec0dd6351c18e1c66ec8` |
| Full series through #0766 | `e9f84d07a3e481c374e61337410de7fb2b7ede5d` | `62634016a55cc144e63da1254ca838f1d2d0c198` |
| With optional H/B | `28a39709119fedc9e08df4213d1dadd1e4dd92be` | `ee819d004a19597837863caa821faa6c0fed4309` |
| With optional H/B/O | `f6dd6fd8c9e40863ad17fa79b220ebe62dcc9b66` | `82f6d25192415bb16dd65207bab22e2370064219` |

Reclaimed **593,920** allocated bytes from my two idle ARCH157 proof source copies by verifying every file's blob/mode against its exact Git tree. Both restoration commands are recorded; the old proof outputs and patch remain. This wave is under 0.5 MiB persistent, yielding net negative scratch usage; no target or other lane was touched.
