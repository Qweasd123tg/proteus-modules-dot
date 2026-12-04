# Reuse skill-file read scratch inside each catalog scan

One scratch buffer is reused across the user/project walk and independently
across the plugin walk. It is cleared before each read and excess capacity is
discarded before the next file. Parsing borrows the loaded UTF-8; only the
existing owned metadata and selected/included body survive. Full reads, size,
UTF-8, YAML, containment, precedence and error text are unchanged. No skill
body is executed or treated as an instruction by this fixture.

13 focused native Skill Pack tests passed before/after; the existing invalid
file test also alternates after failures with valid selected Unicode content.
An additional real filesystem test with three 1 KiB and 128 16 KiB inert files
produced identical catalog digests and order. Allocation request sum counts
both Rust alloc/alloc_zeroed and realloc sizes (including realloc in place):
3-file 227153→219025 B (170→156 requests), 128-file 17517161→9198153 B
(7457→6060 requests). Direct peak unchanged in both runs; no RSS, end-to-end
latency, filesystem-I/O savings or provider traffic claimed.

Применение: git am 0001-modules-skill-scan-scratch.patch
База: d552c43e8e3e021b3a32e82e9297be2a4ec0772b
Коммит: 934b25e9d4ad1d3cbcafe048dfdd7199bfb7e1c6
Дерево: 5a626433b9d4e494b84418e6fa4d8f277cd78151
Компонент комплекта: modules
