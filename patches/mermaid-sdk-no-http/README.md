# Mermaid: keep the HTTP client out of the standalone renderer build

Base: `Proteus-harness/Proteus-desktop-extensions@07f720d79d65b7506b7b48510107ed63abe0e315`. **Apply [#1116](https://github.com/Qweasd123tg/proteus-modules-dot/pull/1116) first:** it splits SDK HTTP and Analytics into the default `http-api` feature. This patch opts just Mermaid out.

Mermaid reads themes and content over stdio, runs the existing bundled Node/Pele renderer, and returns SVG over stdio. No runtime manifest, token handling, authority, output protocol, Node launch or worker-lifetime code changes. A Cargo invocation that also builds HTTP-enabled consumers can still unify the feature.

## Verified

Actual `python package.py --package mermaid-render --output DIR` releases with Rust 1.100.1 and Node 24.22.3. The isolated graph no longer has `ureq` / `ureq-proto`. The mixed graph with Usage retains them. Against #1116 alone:

| Selected artifact | Before | After |
|---|---:|---:|
| Rust executable | 1,135,696 B | 910,400 B |
| ZIP including vendored Node assets | 814,372 B | 719,521 B |

All 11 non-executable ZIP entries have identical bytes and modes. The repository wire harness produced 2 equal frames (themed content and preview). The included Linux probe adds 6 exact raw frames, and observes a single child across two sessions, reuse on repeat, cleanup after last close, error and EOF. Run it against two extracted package directories with `python verify-selected-mermaid.py BEFORE AFTER`.

12 Rust unit tests and the addressed unsupported-content test passed on both builds; 13 Node worker tests passed. The existing Linux process test's `/proc/<pid>/task/*/children` scan counted zero after a valid render in both variants here, including serial retries. The included probe records the real child at launch and verifies lifecycle without that lookup. This is not a claim about whole-app RSS or mixed bundles.
