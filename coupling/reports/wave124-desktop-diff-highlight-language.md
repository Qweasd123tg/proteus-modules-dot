# Desktop: borrow diff highlighter language names

Base: Proteus-desktop f4c129e9fefeb143a3ff568445f532fd6d0ec19b. Reviewed against Dot aa937410baa7f486f84827ba2f66cc765c5c70ed. Standalone, src/ui/diff/syntax.rs only.

Diff syntax setup asks for a language on each source side of a file; it does not run this resolver for every visible row. The old helper always returned an owned string and copied the lowercase suffix a second time for an unknown type. The replacement returns borrowed static names for aliases, and borrows an already ASCII-lowercase unknown suffix directly from the path. An unknown suffix containing uppercase ASCII is still normalized into owned storage. The caller and highlighting algorithm stay unchanged.

Checks, Rust 1.100.1: one new pinned-source isolated test passed; 32,270 generated case/path comparisons returned identical language names (case masks may produce repeated cases). A separate comparison used each of the 1,650 unique paths from git ls-tree of the pinned Desktop revision once. All language names matched. For those 1,650 helper calls the counting allocator observed 3,270 allocations / 10,472 requested bytes before versus 0 / 0 after; input collection and comparison were outside the counting window. Examples: src/lib.rs 2→0, image.png 2→0, src/Foo.RS 2→1. This is a helper-level measurement over a filename corpus, not the number of allocations in a real patch or a measured change to startup, RSS, FPS or GUI rendering. Cargo, a real highlighter, and a native window were not exercised. rustfmt and git apply --check passed.

Patch SHA-256: 5360aff02c29e85562a98ff104d1aa59c47bfe48e2b8ecd5e650804c3f7b8c6d.
