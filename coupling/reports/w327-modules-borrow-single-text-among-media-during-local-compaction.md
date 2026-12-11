# W327 Model: keep a single visible piece of multipart chat context

**Ready for Modules review.** Remote Modules `main` was `f01caab3a939fe7ba415e4a6e95f6d6478331cdb`; Dot `architecture/reduce-coupling` was `fa5f3a09e2d1bb1bfa0275c0997c2fc7de712339`. Source: `hook/codex-context-preparation/src/message_text.rs`, blob `411909ff0e62863a41af5fa5358b2ba60ef50269`. Forward/reverse application on stock passed; forward application also passes over Dot #1472. This is the local retained-user context projection, distinct from the remote request ownership in #1545.

The original decision to join strings used the number of raw message parts. A single visible text accompanied by images, a citation, empty text or hidden reasoning therefore incurred a copy of the entire visible text. Instead, count the first two nonempty **rendered** pieces: return none/one as-is; only allocate the joined text when at least two pieces contribute. Single pieces already requiring formatting (e.g. a file reference) keep their owned representation. No changes to separators, token budgets, history replacement, image handling, API or persistence.

**Native verification:** complete local Codex context-preparation test binary on stock and candidate: **61/61 each** (59 existing, 2 probes). Tested exact projected bytes/presence and counted byte length of **4,681** ordered shapes (0–4 raw parts; text, empty, Unicode/newline, file with/without content, hidden reasoning, reasoning-summary and image). Exercised the real user-message classifier and newest-first selection with two different budgets. The 72 matched synthetic meter cases include single-text and genuinely multi-text controls; no live model.

**Peak live requested heap above setup, not whole-app PSS:**
- Text (1 MiB) + image(s), projecting the retained-user text: **1,048,672 → 0 B**. Selecting the same user against a 32-token budget: **1,049,560 → 984 B**. A 300k-token budget still requires materializing the replacement: **2,097,952 → 1,049,376 B**.
- A formatted 1 MiB file + image: projection **2,097,264 → 1,048,584 B**; retention under a large budget showed **no change** (eventual replacement determines peak).
- Plain 1 MiB text: projection **0 → 0 B**. Two contributing 1 MiB text parts + image still cost **2,097,249 B** to project. This does not change the cold history/startup path, the remote model operation, or every turn.

Reproduce with `python run.py` in the workspace; it extracts pinned source, uses the cached Rust dependencies and writes separate test receipts and counts. See `results.json`, `base-suite.log`, `candidate-suite.log`, `probe.rs`. No binaries retained; no upstream changes.
