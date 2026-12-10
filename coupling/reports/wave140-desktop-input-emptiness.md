# Desktop: inspect the input length without materializing its value

Standalone patch on `Proteus-harness/Proteus-desktop@14b8c88787dfa804b3173440926ede92b866e7eb`; dedup base Dot `architecture/reduce-coupling@9a08117da918a3994897bcf5050d367da42c39fa`. This is not a change to preview cutoffs, picker headers, history, or focus policy.

The input component documents that `value()` creates an owned string of the full buffer on every call. Six Desktop predicates needed only raw emptiness. This includes the chat number-key route: an unmodified digit in the chat reaches the option-selection gate before the code checks whether there is a pending question. A populated composer therefore copied the existing draft just to decide not to consume the digit. On redraw, an unfocused toolbar search with text also copied its whole query just to decide whether the field should remain open.

Use the borrowed rope's byte length for these six checks: composer digit gate; toolbar search active and Escape; session list dismiss; global settings search dismissal and focused settings-filter clearing. A zero-length byte buffer is an empty input; spaces and other Unicode whitespace remain nonempty. The rope is indexed already, no temporary string or new API. Focus, selection, event dispatch and the destructive clear operations themselves are unchanged. The fix does not make inserting text or the actual filtering algorithm allocation-free.

**Isolated check:** rustc 1.100.1; genuine GPUI TestAppContext/test window, input and textarea entities, focus handles, and native input updates. Both original and candidate were compiled in one harness: exact full `active` / `clear_focused` functions and the exact conditional expressions for the other four sites. In 36 combinations (12 input strings × focus on search, composer or other), all six predicates matched; short/empty/whitespace, CR/LF, combining marks and large multibyte input were included. Clearing the focused search also checked its actual text after each implementation. Two test functions, **2/2 passed**. Full Desktop command dispatch and rendering were not run.

**Measured operation only**, after setup with an existing 1 MiB UTF-8 input, per call (thread-local counting allocator, allocations + reallocations; cumulative requested bytes, not RSS/peak):

| Predicate | Before | After |
|---|---:|---:|
| Keep an unfocused toolbar search with text open | 13 / 3,144,848 B | 0 / 0 B |
| Ignore a digit shortcut in an already populated, focused composer | 13 / 3,144,848 B | 0 / 0 B |

Fresh-index `git apply --cached --check` and `git diff --check` passed. No new public interfaces, persisted state or wire changes. No full Cargo build, OS GUI, RSS, key-to-paint latency or FPS result.

Patch SHA-256: `02b1f1286a881cc81fd7cca895658acc0a821150f444288fa88644fbd7c98885`.
