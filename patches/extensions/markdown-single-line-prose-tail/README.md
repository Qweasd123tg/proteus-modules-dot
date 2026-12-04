# Classify a letter-led single-line Markdown tail without building an AST

Base: Extensions `4cf29295e66296290d2fa672482c071ce99249d9`.

When validating reuse of a stable prose prefix, a tail on one line that starts with an alphabetic character is a paragraph. It cannot open a code fence, display-math block, definition or later block. Report that route directly. Keep the existing GFM block parser for every ambiguous/multiline input and the existing HTML parser for the inline content. This changes neither wire protocol, root acceptance nor output.

Targeted proof: 61 Rust tests passed on the candidate. Protocol-4 acknowledgement and legacy A/B, 503 sequential edits per mode and 1,509 actual worker output frames compared byte-for-byte, SHA-256 `66a6ca68d66e90c1f2b9c3c4901fb83d2135d6c59cdb453367cacb1021dfe1a5`. Exercises edits, multilingual text, control characters, tables, headings, definitions, code, visualizations, enabled-languages and view lifecycle. Warm worker stdin-to-Done A/B/A/B on a fixed CPU, 19 timed rounds after 5 warmup rounds: long one-line active tail (30 KiB, with a 2.3 KiB stable prefix) 86.8/85.2 to 45.3/42.8 ms median; wire bytes unchanged. Rich warm controls overlap; heading-start negative shows no claimed speedup. The two binaries share the same already-checked plain-text patch, which does not touch this path. This is an extension-process measurement, not Desktop FPS, GPU rendering or total response latency.

Применение: git am 0001-markdown-single-line-prose-tail.patch
База: 4cf29295e66296290d2fa672482c071ce99249d9
Коммит: aed383eecb3cb0fa5ce1143c80d6c48a314d2a35
Дерево: 078210c6244ee887eed246be4f8fb147cb3ab031
Компонент комплекта: extensions
