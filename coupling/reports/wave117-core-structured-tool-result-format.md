# W117 — Render short structured result text without a scratch list

- Core source: `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`; original tree `0de6d898279f6699b67db599c2fe49f5099446b2`.
- Related artifact inventory checked through Dot `f89dbc601ecb5be93871920bfd6d9b8c3c9bd947`. Earlier R66 borrows text fragments during the join; the precise base already uses borrowed text. No later ready/candidate patch modifies this function. #0088 concerns Modules. 
- Patch: `core-format-short-structured-tool-results-no-scratch-list.patch`. SHA-256 `1dda46f0974199fc756c48f6e6e116ac592da2a9ed80bd8fa6ebdf90ea62b1bd`; tree `cafd7c3344c427e51fdd534f7e52816017616f02`. Exact fresh-index forward and reverse in `apply.log`.

## Change

The owned rendering used by the transcript (and other caller displays) used to gather every visible structured fragment into a temporary `Vec<Cow<str>>` even when only one or two fragments survived filtering. The zero-, one-, and two-fragment cases now select the output without that scratch list. Longer outputs keep the same collection and exact-size join to avoid reallocating or growing the displayed body. The sole already-owned formatted fragment still sheds spare capacity; direct error/output selection, blank text filtering, literal media markers, JSON formatting, ordering, newline insertion, status text, and the separate streaming formatter are unchanged. No invocation, admission, module protocol/schema, or session-state changes.

## Native checks

- `cargo +1.95.0 test --frozen -j2 -p proteus-contracts --lib --no-run --message-format=json`; exact artifact `fresh=false`, then native filter `domain::tool::tests`, 6/6. The added test checks 9,330 complete byte strings against the unchanged streaming formatter, including 0–4 ordered source fragments, ignored empty text, whitespace, Unicode, JSON, media, and the direct error/output precedence.
- `cargo +1.95.0 test --frozen -j2 -p proteus-core --lib --no-run --message-format=json`; exact artifact `fresh=false`, then native filter `app_server::transcript`, 63/63. Includes rendering, owned/borrowed result handling and staged journal transcript fixtures. No active profile or real model/provider/tool.
- SHA-256 of Contracts test ELF: `da31b345d76dfa3452de0f6a178396d4a153e11e04156dbbd3243eccaeba65d8`. Core test ELF: `25637ff61b123cd3da40b8811bd773b728bc4d6698fa41bc198ae8cb1031dff4`. Build/test logs contained in the working evidence directory; full workspace tests, GUI and provider integration were not run.

## Allocation witness

`run-measure.sh` compiles `measure.rs` against the exact baseline and patched Contracts, each with fresh native artifacts. A tracking System allocator runs only during the production `text_or_status` call, after all input and reference buffers exist. Both executables assert their rendered bytes equal the unchanged writer's bytes and verify the accounted live bytes equal the resulting String's capacity. Realloc request sizes count in full; allocator-internal transients are not counted.

| Shape | Output bytes | Alloc/realloc calls | Requested bytes | Extra live peak, bytes |
|---|---:|---:|---:|---:|
| Empty visible fragments | 11 | 1 → 1 | 11 → 11 | 11 → 11 |
| One text fragment | 13 | 2 → 1 | 109 → 13 | 109 → 13 |
| One JSON fragment | 19 | 5 → 4 | 171 → 75 | 128 → 32 |
| Two visible text fragments | 12 | 2 → 1 | 108 → 12 | 108 → 12 |
| Text + JSON | 21 | 4 → 3 | 141 → 45 | 133 → 37 |
| Twelve text fragments | 85 | 4 → 4 | 757 → 757 | 469 → 469 |
| One 1 MiB text | 1,048,576 | 2 → 1 | 1,048,672 → 1,048,576 | 1,048,672 → 1,048,576 |
| Direct result | 12 | 1 → 1 | 12 → 12 | 12 → 12 |

This removes one fixed-size allocation request (96 B here) per qualifying result display, not a copy of its body. No latency or application PSS claim.

[Замер выделений](../diagnostics/wave117-tool-result-format/measure.rs).
