# 0220 — One source of ContextPack defaults

Modules `cf544e6063cd434ccb28e4e56748aee6d0e74078`. Removes three handwritten Default implementations duplicating 29 field bindings. An absent or null profile takes the same field defaults as an empty object; schema UI and runtime use that path. Explicit field nulls, empty collections, unknown fields and errors remain subject to the existing deserializer. All three profiles and public schemas remain. Product −48 lines; test fixtures +3.

Before and after: 42 scoped native tests, 394 real build_json cases with a synthetic host (58 simple, 157 repo-aware, 179 Codex) and three entire schemas. All 197,758 bytes match; 290 parsing failures invoked no provider. Excludes Git, exit-wait and symlink tests not relevant to the diff, and the explicitly selected comparison probe is reported separately. No live provider, network, installed stdio module or whole-workspace build. See the adjacent source checks, native output and matrix.
