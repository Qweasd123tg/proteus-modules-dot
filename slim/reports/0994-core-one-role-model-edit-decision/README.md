# ARCH202 #0994: one decision for model-role edits

Core `99d1f6b9dca80b58d55a2cfea3c3d47230c52b2a`; Dot
`85b21f10e605575f9978474993833a3f677f1541`. Production +27/−35.

The model editor used one Boolean expression to allow edits and a second
branch chain over the same four conditions to explain a refusal. A future
rule had to change in both places. Now `capture_roles` derives editability
from the absence of a read-only reason, not by comparing message strings.
Missing role lists remain empty for this projection only; validators are
untouched. The reason priority stays inherited, external, own catalogue,
then non-string choice. Preserve the alias, workflow write target, legacy
`active_provider` fallback, null behavior and all diagnostics. No changes
to provider selection, public types, file formats or access policy.

Strict apply and reversal, candidate first and last:

* Current Core tree `dd5b7b5827d494e463eb18381d34f140f05355f7`
  → `c448b9419ece153a6acfa8179125c93ea02c668c`.
* Current plus #0952/#0964/#0970/#0976/#0982/#0988, and historical stock
  `ef797c48ce4b10e39b821d90f50b45593b26ff4d`, both checked separately.
* Historical stock plus 97 applied Core entries through #0993, including
  #0609 and the #0693/#0934 compatibility variants: all intermediate
  trees matched the ledger, `c7d69440443d658108e351b2292e8a9dbd1f276f`
  → `e6b11b8c4c989b69bdd679b8494de8bf30352d1e`.

Native Rust 1.100.1 A/B, 4/4 tests on each side (one stock test and
three fixture tests). Compiled the full model settings and config
reference modules, with the stock workflow classifier and provider
types; a shell AppConfig hosts the methods. These sources match byte
for byte between current, current+6 and the 97-patch archive per
variant. This is not a full Core, file-persistence, HTTP or GUI test.

5,250 fixture combinations × set/reset produced 10,500 matching
in-memory operations: 792 accepted, 9,708 expected refusals with
unchanged input. This includes inherited and detached roles, external
configs, both catalogue spellings, absent/null/inline model choices,
legacy aliases and malformed inputs. Comparisons included the whole
role projection, error text and resulting document. The 5,345,694-byte
traces matched exactly (SHA-256
`19bd1bd7f2b8c4f92a1f724494ca9d1cb301ef7086bd1ed0db51919b0eb130a5`).
A control mutation allowing edits to inherited roles failed as intended.

Patch SHA-256: `314267360fbfeb7d2aacbc4e18362b8999c6479aefed7d03faeab7f140a0ac46`.
