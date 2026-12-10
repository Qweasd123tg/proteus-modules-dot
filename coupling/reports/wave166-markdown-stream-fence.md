# Markdown: preserve literal fence-like endings of unfinished blocks

Exact Extensions base: 6f23f0b9a5869b7169700625abc564a4984efad1. Dot inventory checked at 7062d247a1e440b81baaac73bd2a8c5e2ee8512e. One source file plus a regression test in that file. #0121 handled language normalization; the older closed-fence patch borrowed already-classified source. Neither corrected the closing-line classifier.

At end of input (including while the reply streams), a Mermaid code block ending with four spaces then tildes could prematurely produce a registered child renderer and silently remove the final literal line from its input. A nonbreaking space after an apparent closer similarly triggered a false match. For display math this could switch unfinished literal text to the math child too early. No external renderer needs to execute to reproduce: the wrong decision is visible in Markdown's own emitted widget.

The existing GFM parser produces a code/math node for an unclosed block at EOF, so the renderer must decide whether the original final line is an actual closer before delegating. Match markdown-rs 1.0.0 raw_flow closing rules used here: at most three columns before the marker, only ASCII spaces/tabs after it; a leading tab at the start of a root-level line already takes four columns. Keep the existing marker length checks and exact source ranges. Valid registered code/math still goes through the same primitive. No changes to protocol, package capabilities, cache keys or Markdown parser dependencies.

Native Rust 1.95.0 exact Markdown suite: stock 67/67, patched 68/68. Two native protocol-4 Markdown processes were given the same 834 synthetic render requests, each with code or math registration, multiple line endings (LF, CRLF, CR), indentation, punctuation and whitespace:

- All 144 legal closers produced byte-identical frames with the correct original child source. In 342 streamed completions (append a real closer after a fake one), both produced the same complete source including the earlier literal marker.
- 216 previously misclassified unfinished requests are now literal code/prose instead of a premature child. Another 126 already-correct unfinished requests are byte-identical.
- Six indented-code examples (both code markers across three line endings) again show all authored marker lines, following ordinary indented-code deindentation, rather than only the middle line.
- SHA-256 of the patched 834-frame transcript: 53f4d9017337f3a0dcfd2d614c296a253cfaa7048aba202e6100a11510f663ca. Strict forward and reverse git apply checks passed.

Targeted native/protocol checks only; no GUI, GPU, actual diagram/math child execution, full Desktop build, or performance measurement.
