# Analysis: put initial disclosure state in the widget builder

Apply extensions.patch with git am at Proteus Desktop Extensions
becff33c60ad87421f096020b7a6b0d5584a9b46.
Verified result tree: 0b291ca7844da75244737cc7b2996f65647397fc.

The analysis page passed a zero-sized Open value through turn summaries,
step dispatch, and every step-specific card. It never carried any state.
The disclosure builder now owns the same suffix rule. Desktop still owns
subsequent toggles; neither widget schema nor the read-only analysis
endpoint changes. No runtime or memory claim.

19 analysis tests passed. Native before/after workers returned eight
byte-identical JSON frames from an authenticated synthetic fixture covering
preview, turn summary, model, hook, tool, compaction, and closing a step.
