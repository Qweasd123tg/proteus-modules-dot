# Files: transfer decoded Git paths into the retained decoration cache

Base: `Proteus-harness/Proteus-desktop-extensions@07f720d79d65b7506b7b48510107ed63abe0e315`.

**Remove:** the owned compact (or legacy full) Git HTTP response was borrowed solely to clone every path into the persistent Files map. Files now consumes that response and moves exact-fit decoded strings into the map. Excess capacity is still compacted instead of being retained, and unused legacy metadata can drop before insertion.

**Keep:** Files still owns directory color rollup, duplicate-row semantics, unknown-status membership and lexical filtering. The compact HTTP path, exact old-server fallback, terminal error handling, menu rules, protocol and query cadence are unchanged.

**Verify:** native selected release ZIPs built before and after. The current repository wire harness returned the same 22 frames byte-for-byte, including compact Git, legacy fallback and a session-not-found response that must not fall back. Rust tests verify the retained key keeps its original buffer for exact-fit strings and still has compact capacity for oversized input, while the folder color stays the strongest seen. Strict forward/reverse. No whole-app performance claim.
