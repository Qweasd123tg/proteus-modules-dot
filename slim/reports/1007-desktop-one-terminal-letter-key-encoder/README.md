# ARCH204 · Desktop #1007 · One terminal letter-key encoder

The terminal input encoder used two implementations for letter-terminated
cursor and F1–F4 sequences. Now both families share one branch and use the
existing CSI formatter for modifiers. The caller picks only the unmodified
mode: cursor keys follow the terminal's application cursor flag; F1–F4
always choose SS3 when unmodified. Numbered function keys, Alt prefixing,
plain text, unknown keys, input ownership and the public API are unchanged.

**+13/−23 product lines** (net **−10**, **−219 source bytes**), one file.

## Exact patch checks

Desktop current: f00a3739aebe3b2aed6db43e5212dc491823747b.
Historical base: 8814d334d39484e34da734d324d1e34ff415cc53.
Dot: 5338db2e213f985340fdd55a4a977bbcc73a8050.

| Route | Before tree | After tree |
|---|---|---|
| Current | 6e0ab12e796228dfbeffaa7728c5f3c81f2379b0 | 079ff9d6bef50195e47405a1e4e9647066a5f3c8 |
| Pristine historical | b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64 | acceeaed003881d85980071a6d082bd955595ef2 |
| Historical + 135 Desktop patches | 871f83fa09aea236658722a902b6b7196ed1c831 | bc067b679327c0051243dd3af0af6ca5c572947d |

All three routes passed strict forward, duplicate rejection, whitespace and
exact reverse checks. Reversing the 135 historical predecessors restored
the pristine tree. Patch SHA-256:
819f0ee3eb66e29f0840f0fe7d4020ae8ffeb5861af78434e42d13c00f140485.

## Native headless A/B

Rust 1.100.1 tested the exact dependency-free keys.rs: **4/4 each side**, two
stock tests plus two fixture checks. Current and composed historical
keys.rs are byte-identical before and after; each A/B variant therefore
matches both exact source pairs.

The main matrix compares **15,936** combinations of ASCII keys and control
bytes, named keys, Unicode, missing/empty and typed text, both cursor modes
and all eight modifier masks. Each side accepts 11,416 combinations and
emits 45,724 bytes. At 160 additional cases per side, the cursor/F1–F4
sequences are checked against independently specified byte arrays.
An initial fixture-count assertion was corrected from 15,840 before the
successful before/after run; production input and code did not change.

Uncompressed traces are byte-identical, SHA-256:
e6207edd633c0b7fddd746736557fc8881fde7c3ac1fb9a4913034e3ce6b8041.
No GPUI, PTY/remote transport, Ghostty build or whole-app performance claims.
