# B65: reuse a single formatted structured tool-result piece

Exact Core `5f47abc619b0086c0a09ab52d82eb2e65f59977a`; only `ToolResult::text_or_status` in `crates/proteus-contracts/src/domain/tool.rs` changed. No active queue patch owned that file and the exact change strictly applies to the saved and copied `b65start-core.index`; see `coapply.log`. Production source and actual queue are untouched.

For a single effective structured item (including JSON), the formatter already owns the fully rendered string before joining the list. Rather than allocating and filling another String while the formatted one is still live, move the sole piece and right-size its capacity. Borrowed text is still copied once, and the separate output/error precedence, empty success/failure labels, order/newlines for multiple items, media contents and the bounded writer path are unchanged. No tool capability, protocol, persistence or permissions change. Shrinking the allocation can still call realloc and may move/copy memory inside the allocator; no claim of eliminating all copying or allocation requests.

The 2.54 MB native bridge compiled the exact old/new tool module. All **12 tests** passed: the five existing tests on each side plus 162 paired cases checking exact display bytes, returned capacity, serialized original ToolResult bytes and bounded writer success/error outputs, and an allocation comparison. Cases include empty and explicit error/output precedence, borrowed/ignored empty text, Unicode/NUL/escaped JSON, one media item, and multiple items.

| Synthetic formatter input | Additional heap high-water before → after |
|---|---:|
| One JSON object, 1,048,587 output bytes | 3,145,853 → 2,097,266 B |
| One escaped JSON string, 2,097,154 output bytes | 6,291,554 → 4,194,400 B |
| Large borrowed text, multi-piece and direct text | Unchanged in the measured fixtures |

Returned capacity, allocation request count and cumulatively requested bytes were unchanged in the measured examples; the difference is that the two large buffers are not simultaneously owned. Synthetic formatter stage only: no full Core build, real transcript/display client, Portable, timing or app RSS/PSS claim. No publication.

Применение: git am 0001-core-move-single-structured-display-piece.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: 40d535ae24f113abae2abf97fec36d0f07aad8df
Дерево: b8905270f4bdc37ce8d15fcaa619b532ea6f2596
