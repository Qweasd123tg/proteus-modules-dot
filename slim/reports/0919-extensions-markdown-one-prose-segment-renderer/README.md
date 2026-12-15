# ARCH189 — one Markdown prose-segment renderer

A reusable cut and the still editable text before a code fence or end-of-file
need different retention transitions, but they need the same rendering
operation. The two paths now use one local owner for creating the prose
identity and passing the precise UTF-8 slice, old segment iterator, reference
table and inline math policy to the renderer. The cut alone advances reusable
prefix state; the still-editable tail still does not. Neither the source
bounds nor the fallback that makes an empty document renderable changed.
The closure borrows the existing iterator and reference table; it retains no
extra AST, parser buffer, string or widget. It does not re-open the previous
Markdown visitor experiment. One production file, **+11/−14 Rust lines**.

## Applicability

| Exact input | Before tree | Candidate tree |
|---|---|---|
| Current Extensions cb20fdc002bda77c44e9e1041b15c18b7e4bd4f5 | 7914ffb417a3af972b70388800ad880877285366 | 1a392ca456284b819df5e7d3d6eabafdb5b6f13c |
| Extensions a9a1b478530104319ee2ade4dd09c912d23bab68 with 82 archived Extensions patches through #0913 | 8af449797e9fde9e125997811029595fe38e11e8 | 8ed2d0bdcdf7f4d7e6bc05757208370474623272 |
| Minimal archived variant: a9a1b478 + #0478 → #0667 → #0680 | 9f28e09cf48a12be81e111dd5cb0bfe18dce26f3 | 1db233f1be9f6134082cc50b2d9c4a4b071440aa |

The primary patch SHA-256 is
`06070ebf936be94ab19e28b035481587654ad0d1cebd3967d15a298e24aa547c`.
These three forward/reverse applications used `--whitespace=error-all`
and returned exact original trees. The archive came from Dot
`53fd38a9a7767714f48fa57036d49dde21b3f0e3`, with the #0877 archive
variant and no optional Markdown fix. Bare a9a1b478 has a separate cut
admission in this block; direct application there deliberately fails.
The minimal archive is an applicability check only; current and full
archive are the native A/B variants.

## Verification

- Rust 1.100.1, `cargo fmt --check -p extension-markdown-render`,
  Cargo locked/offline tests and build. **350/350**:
  86 unit + 3 integration on each side of current; 83 + 3 on each
  side of the full archive.
- [Existing #0796 worker series](../0796-extensions-markdown-one-plain-code-path/wire.py),
  two runs of each exact debug ELF: 4,074 messages, **3,562 raw frames**,
  92 exact child-source assertions per run. All eight outputs equal
  3,124,661 bytes with SHA-256
  `f0c831ae64a5131d2a3c7023fc75c1aff22003ca9674057c525da6e18a66ae9d`.
- Stock protocol smoke 8/8. Two frames/1,441 bytes per run, SHA-256
  `e7b7759aefe62ca95e61c3a16264fd9fbc388003c8c250094e1de90d2ea6d748`.
- [Dedicated actual-worker corpus](prose-wire.py): empty/fence-only documents,
  adjacent code blocks, LF/CR/CRLF transitions and the 1,535–2,048-byte cut
  boundaries, reference updates, streamed edits, close/reopen, and more than
  128 potential cuts. Four runs of each exact ELF yield the same 64 raw
  frames (1,138 rich-text widgets, 1,957,447 bytes), SHA-256
  `11647c3adc3136360d2259e075df253fef72ecd85f17d0f82fca557ce4d5c396`.
  The eight long-views' text widget counts stayed
  127,128,129,130,130,130,130,130; this includes the tail and is not an
  assertion that the policy admits 130 reusable cuts.
- Scope-local max-RSS check from Linux `wait4` for the same 16 worker runs:

  | Build | Before, KiB | After, KiB | Median before → after |
  |---|---|---|---|
  | Current | 6768, 6748, 6844, 6828 | 6820, 6720, 6736, 6764 | 6798 → 6750 |
  | Full archive | 6604, 6872, 6900, 6912 | 6832, 6804, 6980, 7224 | 6886 → 6906 |

  Ranges overlap and medians move in opposite directions. No observed stable
  memory change on this corpus; no claim about other workloads, overall RAM
  or timing. No Desktop, GPUI, real Core, or external renderer was started.

Run the narrow corpus via `python3 -B prose-wire.py /path/to/markdown-render`.
On Linux, compile the [optional peak-RSS launcher](rss-run.c) using
`cc -O2 -o rss-run rss-run.c`, then pass `./rss-run` as the second argument.
