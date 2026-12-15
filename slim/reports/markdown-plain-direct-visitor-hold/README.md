# HOLD: Markdown plain links direct parser-to-HTML handoff

Removing the intermediate range list appears attractive but lengthens the
lifetime of the growing HTML string across parsing passes. Do not land this
variant. This is independent of the ready Plan patch; both Markdown source
trees were restored to their before versions.

The rejected diff (SHA-256
`64a1bad0aebe5d8f7103dbbbf746c2401ad6e9ea7d1335e348f71dc5ee2c0267`)
replaced the private `Vec<Range<usize>>` with a visitor. The same plaintext
parser, crop rules, literal escape function, scheme admission and UTF-8
positions still drive the root. All 350 native tests passed across current
(89/89 ×2) and historical stack (86/86 ×2), all eight controlled worker
passes emitted the same 299 raw frames from 300 inputs and 2,635 links
(1,042,211 B; SHA-256
`74d1b785bcd573477dee64171f7f07f900fda404fd7d3fd623430306600e6768`).
This is behavioral evidence, not a memory green light.

Linux `wait4.ru_maxrss` captured each real Markdown worker's high-water mark
on current Extensions before/after, fresh process per fixture, interleaved
AB/BA/AB/BA. A separate tiny C launcher forks before executing the worker
so the Python fixture generator's memory high-water mark isn't inherited.
The early measurement without that launcher was invalid and isn't used.

| Synthetic plaintext | Before median KiB | Candidate median KiB |
|---|---:|---:|
| control 4 KiB | 2,774 | 2,792 |
| mostly ordinary text, two isolated links, 1.10 MiB | 6,878 | 6,868 |
| 8,192 dense links, one span | 14,454 | 14,672 |
| 16,384 dense links, one span | 25,778 | 26,268 |
| Two dense link blocks separated by a 135 kB blank-line-bounded interior, 673,454 source B | 15,258 | 18,484 |

The last case was worse in all four interleaved pairs: +3,226 KiB median,
+21.1%. Same raw reply bytes in all eight cases. Peak refers only to this
native worker, not total app PSS, real chat workload, or virtual display.
The candidate keeps already rendered HTML while parsing the next block;
baseline lets each Markdown AST go before allocating HTML. Keep the bounded
range handoff unless a replacement also maintains that lifetime separation.
A runtime fallback would introduce two assembly mechanisms for a narrow gain.

Reproduction: build the two workers with matching Cargo/profile/settings,
compile the launcher `cc -O2 rss-run.c -o rss-run` and run
`python3 -B memory.py ./rss-run /path/to/baseline-worker /path/to/candidate-worker`.
`wire.py` is the paired rendering corpus and `results.json` preserves the
four observations and output digest per binary and case.
