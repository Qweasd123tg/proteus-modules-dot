# Build grouped model picker options once

Extensions base: `1981a9bc21820da9ad76f32aa2215fcf3c1625fb`.
Result tree: `f88b9339c27c828931ff6a4e5b2a2ebe8d01c205`.

Apply in Extensions with `git am /path/to/extensions.patch`. A clean apply reproduced the result tree.

Previously the group index retained JSON rows that were then serialized again into the final picker. Now groups borrow model and label strings from their existing catalogue holder, the final rows are built once in the original order, and the option array moves into the picker unchanged. No dependencies were added. Existing SDK picker/header semantics, provider and model keys, first duplicate, hidden/current selection and legacy fallbacks remain unchanged.

Exact Extensions: 398 native tests passed. The original and patched native processes emitted four byte-identical raw popup views: grouped, partially unavailable, unavailable, and legacy. An isolated probe using the actual renderer on a synthetic catalogue (1,601 source entries, 1,201 options) allocated 36,279 → 17,060 times, totalling 3,562,379 → 1,280,652 bytes. Final retained widget heap was exactly 1,109,933 bytes in both versions. These are local allocation measurements, not process RSS or UI latency.
