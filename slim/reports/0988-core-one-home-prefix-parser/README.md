# ARCH201 #0988: one configuration home-prefix grammar

Core `99d1f6b9dca80b58d55a2cfea3c3d47230c52b2a`; Dot
`921ddac5efa8f5536891d7fa14af05430c907d1a`. Production +7/−13.

Recognize `~`, `$HOME` and `${HOME}` in one place. A complete
token returns HOME verbatim; a slash after it gives the unchanged
platform path-join behavior. Missing HOME, non-UTF-8 input, lookalikes,
backslashes and unsupported expansions remain literal. Preserve the
caller's owned fallback. No file I/O, environment writes, globbing,
new accepts or loader changes.

Strict apply and reversal verified, candidate first and last, on the
current Core commit, current with #0952/#0964/#0970/#0976/#0982,
historical stock `ef797c48ce4b10e39b821d90f50b45593b26ff4d`, and the
same historical stock plus 95 compatible patches. Extracted helper
matches among all four bases for each variant.

Narrow native std-only Rust 1.100.1 A/B, 3/3 tests each. All 10,752 paired
cases yield byte-identical traces (346,052 bytes, SHA-256
`025814b27cb06b748d18c340748b348abbd883da08e44ad8d17bf0ebacf7a5c9`).
Additional assertions cover non-UTF-8 Unix inputs and HOME, fallback
path ownership, Unicode, relative HOME and special separators.
Windows-style drive, slash and UNC spellings compared on Linux, not a
Windows run. Changing the slash boundary is caught by the fixture.
No whole Core or performance run.

Patch SHA-256: `d8cb60ce6b28d48276da678220ffaee5738a8a39f615c1bbb531a0b154b6342e`.
