# Skill-pack YAML span V1.4 — HOLD (not accepted)

Scope: Proteus-harness/Proteus-modules, base `b7166c3680e2e8b16e4f4130742fbd7b2283444b`, path `tool/skill-pack/src/discovery.rs`. Candidate patch 6,271 bytes, SHA-256 `ad955d315dc58afdad8203dbf986af64ca60c5fc73904cbcd2b43fa0fca10b47`. Preserve the already-found YAML header span instead of scanning the same header again after UTF-8 validation; selected-body, legacy and malformed fallbacks remain shared. No root, body or validation policy changes.

## Verification and method

- Actual optimized x86-64 fixture links exact old/new source and actual pinned serde_yaml; ELF SHA-256 `b8a0d2197fa8387e825f7451cccb92db8c12ebfb49be26317e773d4764ce8f17`. Disassembly confirms B can skip a redundant frontmatter split in both measured frame and actual file parser, while retaining the fallback and typed YAML parsing.
- All 26 synthetic parity cases passed, including complete decoded documents/warnings/errors, selected body, raw frame/byte parity and size hints. Parity SHA-256 `e8a9f0d04ad7e4140d8d083c52baf4df7ff6ddd4bd0d3d01ff6203507c642c73`. Frozen data: 358 files, 543 directories, 37,275,735 bytes; inventory SHA-256 `8840501001e1390e966e2dea5e305b39c452bb8ecad28d50a1bfd594c67fca04`.
- Frame: 18 cases × 9 triples × 3 = 486 observations; parse: 21 cases × 9 triples × 3 = 567 observations. Balanced AAB/ABA/BAA; B compared against arithmetic mean of the two same-image A controls within each triple. Table gives median A and B CPU time per operation and median paired percentage shifts. AA is median absolute within-triple difference relative to its mean. Every timing row, cleanup and zero stderr independently checked; raw and completion hashes verified; all 214 protected prerequisites unchanged.
- Frame raw (133,992 bytes) SHA-256 `cc624661c164d4c4e988d5b34f0deeceb847a74f0e0a21a7cf6640a8caa9b83f`; completion `446cdee48a20ab2bc91df98232e5037254500d524d46db3e4d7a1ca7995b2813`.
- Parse raw (156,351 bytes) SHA-256 `af1fcee9141b34bbff0bdf520c4199dc675c3dc43e30650bc26447f2538f6665`; completion `2821df9664ed17d4471db4f3d96cf23d17fdd9884baf08fc7f9e783138bcf083`.

## Observed phase-local results

| Case | Frame paired CPU / wall | File parse CPU A → B (µs) | Parse paired CPU / wall | Parse CPU B wins / 9 | Parse CPU AA median |
|---|---:|---:|---:|---:|---:|
| ordinary-min | −14.02% / −14.15% | 4.936 → 4.700 | −5.71% / −5.78% | 6 | 25.06% |
| ordinary-1k | −29.36% / −29.35% | 12.311 → 11.908 | −8.81% / −8.85% | 6 | 6.57% |
| ordinary-32 | −32.21% / −32.25% | 9.508 → 8.937 | −7.73% / −8.47% | 7 | 12.56% |
| ordinary-128 | −33.08% / −33.25% | 9.342 → 8.731 | −4.27% / −4.22% | 6 | 2.50% |
| selected-short | not measured | 5.044 → 5.027 | −1.44% / −1.27% | 5 | 4.49% |
| selected-large-body | not measured | 30.539 → 30.880 | +1.28% / +1.03% | 4 | 4.39% |
| selected-long-header | not measured | 1,557.950 → 1,543.346 | −2.27% / −2.71% | 6 | 5.30% |
| header16k | −40.08% / −40.14% | 126.306 → 117.621 | −10.02% / −10.12% | 8 | 6.67% |
| header64k | −40.54% / −40.59% | 495.273 → 464.459 | −5.97% / −6.05% | 9 | 3.85% |
| header250k | −39.76% / −39.80% | 1,953.246 → 1,868.685 | −5.09% / −5.20% | 8 | 3.69% |
| header250k-singleline | −30.54% / −30.67% | 1,653.007 → 1,643.744 | −2.44% / −2.26% | 5 | 4.73% |
| crlf | −23.90% / −24.00% | 5.254 → 5.160 | −3.76% / −3.65% | 7 | 6.59% |
| terminal-cr | −17.13% / −17.40% | 4.495 → 4.559 | −0.22% / −0.09% | 5 | 8.84% |
| legacy-eof | −4.39% / −4.37% | 4.581 → 4.372 | −1.65% / −1.47% | 5 | 8.01% |
| bad-opening | −1.60% / −3.96% | 2.094 → 2.071 | −3.89% / −3.56% | 5 | 13.04% |
| missing-close | −5.11% / −4.95% | 2.218 → 2.238 | −2.07% / −2.80% | 6 | 8.68% |
| bad-yaml | −6.45% / −6.13% | 3.538 → 3.566 | +2.48% / +2.48% | 3 | 1.99% |
| bad-utf8-header | +3.92% / +3.75% | 2.102 → 2.158 | **+6.94% / +6.39%** | 3 | 4.07% |
| bad-utf8-tail | −2.79% / −2.86% | 2.109 → 2.069 | −1.28% / −2.19% | 6 | 5.30% |
| overcap | −7.38% / −6.98% | 23.060 → 22.599 | −2.36% / −2.01% | 6 | 7.60% |
| overcap-utf8 | +2.43% / +2.85% | 15.687 → 14.439 | −8.94% / −8.12% | 6 | 14.24% |

Frame header64k, header250k and 1k/32/128 ordinary controls: 9/9 B below both A. In actual file parsing 64k was 9/9 below both; 16k and 250k gave 7/9 and 8/9 below both. Frame ordinary-min remains noisy (AA median 11.16%, 5/9 B wins). Parse ordinary-32 had an AA max 109%; bad-YAML AA max 180.55%. Do not overinterpret small shifts.

**Decision: HOLD; preserve as a negative result.** The bad-UTF8-header defensive case has paired parse CPU +6.94% and wall +6.39%, with B above both A controls in 5/9 triples, versus median AA spread 4.07% CPU / 4.30% wall. CPU paired differences by block: +18.54%, −5.27%, +6.94%, +7.57%, +17.99%, +9.24%, +0.12%, −2.96%, −7.45%. Earlier frame direction is also adverse (+3.92%). This is not proof of a causal or stable regression, but does not clear the adverse performance gate. Catalog measurement not run; no rerun or retuning in this record. No allocator, PSS, RSS, full-product performance, or native-package acceptance claims. This candidate does not count toward accepted DOT patches.
