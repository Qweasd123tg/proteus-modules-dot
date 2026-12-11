# W226 Modules — one byte budget for Codex context truncation

Modules `da7b5949fea15e1ce89d961e13f71bfa892040e7`; patch SHA-256 `2543e8a53acc30d930a9d6c44916eabe31d96820a006857eda58b4ee1a9fa92f`.

The local and remote history preparation paths call the same UTF-8 text truncator. Its former private single-caller helper recalculated the byte budget and compensated for a case already excluded by its caller. Handle fit, zero budget and middle truncation in one function. Once the fit case returns, text.len() > max_bytes, so the left and right windows cannot overlap and both subtractions are safe. The existing byte-to-token estimator now owns rounding for the marker as well. Saturating conversion from the external budget remains unchanged; this is a refactor, not a claimed startup or RSS improvement.

**Validation:** offline rustc 1.95.0 on exact production std-only functions from pinned Modules. Forward/reverse apply checks. Two native tests per arm; an independent character-iteration reference verified 102,650 outputs per side covering mixed 1–4 byte scalars, empty/zero/exact fit, partial UTF-8 boundaries, very large budgets (including usize::MAX) and a 420,000-byte string. All length-prefixed results hashed byte-for-byte identically: `71c3a254e3c7ab4010573f81b146480a033fef0fceb360a43e1e50765f982120`. No full hook, ABI, live session, or provider run. No upstream writes.
