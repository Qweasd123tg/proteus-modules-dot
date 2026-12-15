# ARCH176 Core: use the already serialized file-search query fields

Hosted FileSearch transcript cards expose both the raw provider activity
and the display arguments. The old branch serialized the typed query list
again when building those arguments. This patch builds provider metadata
once, copies its already encoded queries into the required separate wire
field, and builds the count from the same typed results slice. The two
wire fields and their order are preserved. WebSearch keeps its old
argument serializer. Status, citation ownership (including repeated tool
IDs), narrative, and output ordering are unchanged. Presentation only:
no runtime admission, policy, tool execution, ACK, or cancellation changes.

One file, +15/-11. The broader WebSearch trial was discarded: reusing its
nested action object increased requested bytes in the fixture even though
the JSON matched. The submitted patch does not contain that change.
`trial/` retains the rejected diff and receipt for comparison.

## Exact Git evidence

Dot `c52a5cef1c37631382c747861bc24ac29a746aa6` through #0838.
Twenty-one strict forward, whitespace and exact reverse checks. #0631
absent; #0693 is the after-#0682 variant. All source outside this one
renderer and the actual wire DTOs, domain types and citation owner
are checked byte-identical in each tree pair.

| Core source | Before tree | After tree |
|---|---|---|
| Current `438d692256c7ba7816752ce707d71127a6ceed73` | `7b87982e7c0ffe4a26130b460ee4e1d23c0de52b` | `78c5c6aafc9dcbf699814026205a3c2a69feb34f` |
| Current +#0799/#0805/#0811/#0817/#0822/#0827/#0833 | `82ae9ef07bbef6f3c1cd2224a7afffdf5ceabe97` | `e3ba24ac4f732917de675544fba8ee03011dd534` |
| Historical clean `ef797c48ce4b10e39b821d90f50b45593b26ff4d` | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `612611965dfd4195d7c917ce727bb63b5c94d98d` |
| Historical compatible 71-change Core series through #0838 | `201f0e796c44b8f9865f4ccb089b19630d3dfade` | `8081451e8079c20b13dac14ee03ff5de1fd01dce` |

Root's independent alternate-index checker also ran current clean and
current plus pending Core patches. No original repo or remote writes.

## Native projection differential

Rust 1.100.1, warnings denied, compiled the actual hosted activity/citation
definitions, transcript card renderer, row finalization and serialization
DTOs. Unused domain fields were modeled and not populated. On each side,
1,440 fixtures (1,152 web / 288 file) produced the same live and finalized
cards, plus 480 mixed repeated-ID citation series. Inputs exercised
Unicode, empty queries, unknown statuses/actions, nested metadata, special
floating point scores and finalization. An independent field, label and
routing oracle and the exact JSON agreed:

`1ee32f06b2a1c2e30d9e8b678f96eab2b6af0c0d9d7b189fab209e94e1ef2e6c`.

The existing hosted-page action test passed on each side; all four
bases passed both evaluation orders (16 native runs). Using results
instead of queries or incrementing the displayed count both failed the
independent oracle.

Isolated allocator trace, one card append per scenario, counts malloc/
realloc requests and their requested bytes (not retained or peak memory):
FileSearch 19,176 requests on each side; 4,227,950 → 4,197,998 bytes
(−29,952). WebSearch unchanged at 55,669 requests and 8,327,558 bytes.
The rejected broader WebSearch trial wanted 59,280 additional bytes.
No actual provider, HTTP/GUI, authorization, whole-app PSS/speed or full
Core build was measured. Reproduce with `python3 -B verify.py` and
`./run.sh` for the four bases' before/after labels and
`negative-file negative-file-count`. Temporary indices and compiles were
kept in /tmp and removed.
