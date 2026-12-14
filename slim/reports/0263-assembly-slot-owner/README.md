# 0263: Write the diagnostic slot owner directly

Base Core `67be9d73c1344135ec857bf2859345179a103679`. [Patch](../../ready/0263-core-remove-assembly-slot-owner-map.patch). Production +12/−15 (−3).

Remove the temporary owner map and the second pass over diagnostic slots. Record the derived component ID when the existing selected-export branch identifies it, reusing the String on replacement. No change to authority, validation, selected module ID, runtime registration or launch. On malformed synthetic declarative input, the last matching export still supplies the displayed owner; the real duplicate-shape check remains separate.

Four exact hunks and source reversal. Focused Rust uses actual resolve/build/types/render, duplicate-shape validation and standard export authority, with a fixture catalogue and bindings. All 415 scenarios matched in three pairs. On tested selected-export shapes one allocation was avoided in the isolated construction. Not real module launch, whole Core, or app memory.
