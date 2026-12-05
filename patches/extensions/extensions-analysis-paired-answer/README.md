# Analysis: reuse the first rendered buffer of a two-message recorded answer

Component: Extensions, packages/analysis/src/details.rs. Base c21fb7d68a1240c49b362f664eca7cd6dbf83619. Native checks used the exact B173 view (32 queued Extensions patches), not a newly fetched head. Patch is standalone on base and commutes both ways with all 32 active Extensions diffs, including exact original tree after reversing (coapply.log). SDK/API/surface/IPC unchanged; no production binaries published.

When a model step records two response messages, the previous code formed a heap Vec of two Cow values then constructed a third string for the joined disclosure. The new branch retains the exact separator. Borrowed first messages go directly to a two-entry stack array and the exact final string. When first is already a formatted owned tool/file/fallback string it extends its owned buffer with exact reservation. Zero, single and three-or-more messages continue down the identical production path.

Native package: same exact SDK source + fingerprint-matched dependency rlibs on Rust 1.95.0; all 24 built-in Analysis tests passed on both. A separate allocator oracle compared 360 combinations per side (0/1/2/3/7/16/17/32/33 messages; different sources, sizes, mixed kinds, invalid and Unicode). Each matched the original complete-text reference. Also 930 serialized full step-card trees (50,255,070 bytes) per side matched SHA-256 c639c02a2a359e6026cb597b9860d0c1b78c01c289cf2d72ed088864ed4273ef. Independent before/after native Analysis worker protocol 4, local synthetic HTTP: 21 page renders, 42 ordered HTTP requests and 231 identical raw NDJSON responses/1,464,890 bytes, including response.messages, direct messages and failure.completed_messages (before/process.log and after/process.log).

Two ToolResult messages with 128 KiB output each: additional live allocator-requested peak for joining only 524,438 -> 393,293 B; allocation/reallocation requests 6 -> 5, output exact 262,196 B. Two ToolCall with 128 KiB string arguments: 524,506 -> 393,344 B, requests 12 -> 11. Two 23-byte plain text messages: 96 -> 48 B and 2 -> 1 requests. Two borrowed large texts save only 48 B; counts other than two unchanged. No claim of process RSS, end-to-end FPS, broad application gain, or frequency of paired answers in real histories. Logical reallocation counts exclude allocator-internal overlap.

Rejected alternative: streaming append for arbitrary numbers of messages made the plain-text 33×128-KiB stage peak 4,326,232 -> 8,388,672 B (see rejected-growing). It is NOT part of candidate.diff.

Recheck: bash build.sh; python3 -B proof-gen.py && bash meter.sh; bash process.sh; python3 -B coapply.py. Tests/metrics in isolated private builds; requires exact B173 source/deps/gate above.

Применение: git am 0001-extensions-analysis-paired-answer.patch
База: c21fb7d68a1240c49b362f664eca7cd6dbf83619
Коммит: 0add80affd0b478a367464f7f360e763eb1c7aed
Дерево: 2b1b25646294dc65709713f56abda6ee1ecb90e2
Компонент комплекта: extensions
