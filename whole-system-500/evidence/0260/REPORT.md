# Modules: one file-delivery pipeline for optional Pi and OpenCode

Base Modules f76370ec8c21d2695eb3a46be26ae40d960bb0cd. Apply the same patch to the pinned base or in the numbered series; #0247 applies beforehand in the ordered series. No change to the main Rust provider, installed protocol or runtime dependency tree.

## What became shared

The two existing commands keep their own npm options, package files, component lists, launcher text and metadata policy. The actual filesystem delivery is now owned by one private helper: create the package directory, copy the declared files and dependency tree, materialize component files, write and chmod the launcher. Pi keeps flat component discovery; OpenCode keeps recursive discovery excluding tests, followed by the two pinned seeds. The shared helper resolves from the installer checkout, not the caller's working directory. It is source-only. OpenCode's detached metadata writer remains importable without the helper, and neither runtime payload contains it.

Product: +67/−47 lines; test seam: +2/−1. This replaces two delivery implementations with one; it is not a net code-size reduction. The suggested separate preflight was discarded: it would change which failure is returned when an early output conflict and missing late input occur together. No new transaction, live replacement safety, release-time or memory claim.

## Checks

- 351 byte/mode/operation/error comparison pairs on each base and each interpreter (Python 3.12.16 and 3.13.5): 148 successes, 195 error scenarios, and eight help or argument cases per matrix. Included repeated installation, late missing inputs, prefix retargeting in fixtures, and existing file/link behavior. No real npm, external process or network in that matrix. The npm call is an inert recorder.
- Pinned Core checkout/command and Desktop source-export functions were exercised in local synthetic Git fixtures: source paths were chosen from the real Modules manifest (128 entries), plus five relevant top-level or new files. The archive contained the helper; the checked-out and extracted trees produced 102 matching payload files, including exact modes and byte hashes. Some unrelated contents were inert placeholders. No full release, real install or worker process was run.
- Independent exact Git apply/reverse: 779 Modules entries, 22 numbered changes with six prerequisite patches on the stacked variant. Final clean tree 1cb3cd05bc531c38c783d348289abb895c93c723 and stack 9d0eacf3a6cad3f73df10174645c99da436b3571, both reversed exactly. Patch SHA-256 5a1bbc9159df6acba332ea26918f175c846cc1f90596fe50cbe445dd89bed70d.
