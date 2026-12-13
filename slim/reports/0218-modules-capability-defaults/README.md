# 0218 — Share OpenAI-compatible model capability defaults

Modules base `cf544e6063cd434ccb28e4e56748aee6d0e74078`. The configuration schema and runtime provider profile now resolve flags through one function. Nested settings still win over flat settings, invalid explicit values remain errors at runtime and have no suggested value in the editor, and existing Codex and Go defaults stay distinct. Product delta: +12 / −21.

Before and after: 16 scoped Rust tests and 2,817 matrix cases per side (57,535,854 identical bytes). Scope includes raw JSON duplicates, nested/flat priority, invalid values, error order, Codex config prefix and Go transport selection. No live provider, HTTP client test, whole-crate build or memory benchmark. Rust 1.95.0 used cached libraries with matching relevant Core contract source trees. Compared with the tested candidate, only the placement of a private module declaration was formatted; all 12 compiled harness inputs per side remained byte-identical.

The patch applies, passes Git whitespace checks, and reverses to the original tree. See source hashes and matrix evidence alongside this note.
