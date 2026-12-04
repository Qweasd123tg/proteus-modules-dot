# B81 Core: shift only the changed transcript suffix for late reasoning

Base 5f47abc619b0086c0a09ab52d82eb2e65f59977a. When a readable reasoning part arrives after its answer row, inserting it before that answer usually moves only a few tail rows. The display projector previously walked every accumulated tool, reasoning and answer index for each insertion. For short tails and sufficiently large indexes, walk just the moving rows backwards and update a lookup only if it selected that exact old row. Tool IDs still select their latest card, reasoning the last registered row and answers the first. Reverse order prevents one moved index from being interpreted as a different old duplicate. Small indexes, long suffixes or oversized tool IDs keep the original broad walk. No output identities/order/revision/permissions/cache or read validation change.

./run.sh: actual archived transcript scan/row projector with matching warmed Contracts/Semantics, inert supplied journal records. 42 focused tests passed, 144 exact row-wire/full lookup map pairs across bounds/duplicates and resets, additional oversized-ID case, 20 strict archive output/error/scan-order pairs. Concurrent renderer test captures an old immutable history before a switch, validates old/new journals and verifies each read still emits only its own revision's rows. This is not live storage or HTTP revision testing. No full Core, Desktop or Portable run.

Across 21 interleaved local CPU timings, synthetic canonical messages with late reasoning after the tool row: 1,024 groups 10.70→6.67 ms, 3,072 groups 57.38→17.99 ms. Control with no late inserts at 3,072 groups 15.49→16.02 ms, overlapping quartiles. This is the renderer over already prepared inert records, not process PSS, GUI FPS, or production open latency.

./coapply.sh verifies strict exact standalone, #1476/B81 both orders and projected b81start. This lane did not publish.

Применение: git am 0001-core-shift-short-reasoning-suffix.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: e6501d28316530d8826004f26d7b343ef91d4bfb
Дерево: bcbce692a53035798493835cae12cc1f94b42bb9
