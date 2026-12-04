# B62: move the finished-tool display text in ACP projection

Exact Core `5f47abc619b0086c0a09ab52d82eb2e65f59977a`, one owner `crates/proteus-core/src/app_server/acp/projection.rs`. The B32 shared delta-rule patch touches different behavior and strict co-application in both orders produces tree `e447781021308ed88f262a1affaf4ccfcf4bfcfc`. A copied `b62start-core.index` accepted this exact patch, tree `eec8cd64ef4ae163d59e17b0c90f27350ec8d6ba` → `5cf735416d914664169d22411a9e9a719c5e5e9b`; it did not change the actual queue index.

A completed tool update contains both the display string and raw result JSON. Keep the separate raw serialization. For an already tight display string (error if present, even when empty; otherwise output) move its existing buffer from the parsed result, rather than cloning it also. Oversized buffers still get the same compact owned copy. The helper drops the discarded result fields before the update is put into its result vector. The pending-tools set now removes the id via a borrowed string, rather than copying a temporary key. Update order, the optional Plan, serialized bytes, mapping of serialization errors, and projection targeting are unchanged. No tool is called in this path by the test, and there is no permission, policy or lifecycle change.

A 3.45 MB native exact before/after projection bridge used the warm pinned Contracts, ACP crate (2.1.0), unchanged plan formatter and actual error mapper. Four tests passed, including **192** exact byte comparisons over success/failure, absent/empty/present error, blank and Unicode/escaped output, structured content, valid/empty/invalid/missing plan, pending/untracked tools, and unmatched envelopes. Remaining settlement entries were compared as a set because distinct HashSet entries have no defined iteration order. Pointer checks prove selected tight text moves and that reserved spare does not move into the output.

| Synthetic selected payload | Extra Rust allocator high-water surrounding projection |
|---|---:|
| Tight 1 MiB output | 2,101,164 → 1,052,156 B |
| Tight 1 MiB error | 2,100,425 → 1,051,417 B |
| 1 MiB output with 4 MiB spare | 2,101,164 → 2,100,732 B |
| 1 MiB error with 4 MiB spare | 2,100,425 → 2,099,993 B |

The tight cases removed the display-text clone and the temporary ID allocation; the oversized cases still copy the visible text. Outputs retained the same total live heap under the measured input boundary. Input construction and JSON emission of the resulting typed update were outside the allocator meter; wire bytes were compared after it. These are synthetic isolated Rust allocator measurements, not timing, full Core, real ACP client/worker, Portable or process PSS/RSS. No publishing or production checkout changes.

Применение: git am 0001-core-acp-move-finished-tool-display.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: 9c3ff53ae4d40154e508935cf9860c649330a0ca
Дерево: 5dc56d2889eea20338f568506c2f0c7dfb7d715a
