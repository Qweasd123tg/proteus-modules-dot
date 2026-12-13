# 0224 — One route for project instruction discovery

Modules `cf544e6063cd434ccb28e4e56748aee6d0e74078` **after applying Dot #0220**. Candidate SHA-256 `72452f110783c305ca57d1dd4f9e11721bd0daa6204771663c8ab79d111d4cfd`. Repo-aware and Codex ContextPack profiles now use one origin-to-cwd traversal and file selection. Their read limits, byte/UTF-8 handling, formatting and error behavior remain distinct. Product −44 lines, test fixtures +8.

Before and after: 42 selected native tests and 442 independent offline build_json cases (221 per profile). Compared full output against an independent byte-level reference, 364,606 identical normalized bytes. Covers empty and ancestor documents, ordering, raw invalid UTF-8, permissions and limits, including zero. No installed module, network, GUI or whole-workspace claim.
