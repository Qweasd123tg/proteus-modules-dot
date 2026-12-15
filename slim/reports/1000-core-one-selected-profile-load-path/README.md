# ARCH203 #1000: one selected profile load path

Core `99d1f6b9dca80b58d55a2cfea3c3d47230c52b2a`; Dot
`f3d7a47473f4c975677d55599eb4b0f77fe2a586`. Production +11/−21.

Decide the optional load path once and pass that same path to both the
profile loader and its instructions resolver. Removes the separate flag,
panic assumption tying the flag to a path, and reconstruction of the
instructions path. Explicit and inline-selecting profiles still follow
their existing strict route. Only an ordinary default profile may be
absent; permission and other filesystem errors still propagate. Source
observation order, family/domain delegation and error ordering are intact.
No public interface, file format, validation or access change.

Strict apply/reverse and first/last insertion checked on current Core,
current plus #0952/#0964/#0970/#0976/#0982/#0988/#0994, historical stock
Core `ef797c48ce4b10e39b821d90f50b45593b26ff4d`, and the same stock plus
all 98 applied Core entries through #0999. Every applied archive
intermediate tree agreed with its ledger. Current
`dd5b7b5827d494e463eb18381d34f140f05355f7` →
`752b0fb37147321355d1c03a5bd648aa0a1e8a45`; archive
`e6b11b8c4c989b69bdd679b8494de8bf30352d1e` →
`1ff1427431a2dd67060068180c21c9fd59d6d4d4`. For a given variant, all
four bases yielded the same extracted loader/resolver/reference sources.

Focused Rust 1.100.1 native A/B: 4/4 tests on each side. The extracted
loader and path resolver use the real selector implementation with
deterministic filesystem, input-observation, profile-load and
instructions-load fixtures. In 1,200 pairs (225 success/975 error)
the result and complete call trace matched byte for byte: 159,457
bytes, SHA-256
`055ce610ad9cb71f3f43771bc5718a2ee97709b884afab6dd3128f5c3a4c1ba2`.
A mutation that sends a valid inline default through the optional
file probe failed as intended. No real filesystem, AppServer, whole
Core or performance run.

Patch SHA-256: `c5d0340cf12e3c19b19f0f2dfe098ef3d5be3894138d8ea58b1073882eaf4561`.
