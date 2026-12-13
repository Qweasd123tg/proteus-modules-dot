# 0217 — Desktop settings: one owner for the root model selection

Desktop `784ffa11ba26cd473255d6d8e60df826ae03de1f`, patch SHA-256 `7e07f76da7f126d40600c5e44737f927ce8fca2953d1f1ab76c5a087aba16dfa`.

The provider badge uses the existing root preset resolver rather than independently resolving the draft's model. An explicit provider (even empty or unavailable) remains authoritative; a missing or dangling preset uses the first active model module. Hooks, tools and other slot badges keep their previous rules. The live chat and SDK are unchanged. Production diff: +10 / -17.

Verified 20 exact Desktop input blobs, apply/check/reverse of the source slice, and a headless before/after run on Rust 1.95.0 with prebuilt contracts and serde dependencies. Each side passed 65 tests (61 settings, one extracted badge regression, three additional checks); 18,432 model cases and 24 other-slot cases matched. This did not rebuild GPUI or retest the complete fresh Core/Desktop pair. The same prebuilt libraries were incompatible with Rust 1.100.1; no 1.100.1 test result is claimed.

The adjacent source manifest, verifier and oracle are for repeating the scoped run from the pinned checkout and matching dependencies.
