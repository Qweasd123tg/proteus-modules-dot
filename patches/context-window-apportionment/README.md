# Context: apportion chart cells from the existing segments

The Context window chart no longer materializes a separate vector of segment weights. One sum governs both largest-remainder apportionment and the fallback display basis; floor counts and remainders are computed together. Equal fractions still favor the earlier category. No protocol changes or coupling outside the Context extension.

Base: Extensions `0e23516704766f4eeed6b881172f91ef7ebafec7`. Indexed patch and reverse verified.

Five native extension tests and 23 identical decoded protocol messages from real packaged workers. The focused verifier extracted both allocators and compared 32,774 inputs, including equal fractions, empty and zero inputs, tiny weights, and more categories than cells. Not a memory or time benchmark.

Repeat the focused test with `python3 check-allocator.py BEFORE/packages/context/src/window.rs AFTER/packages/context/src/window.rs`.
