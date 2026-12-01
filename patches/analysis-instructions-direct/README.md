# Analysis: build instruction details directly

The model step's instruction panel used to format each block into its own String then copy all of those strings into the disclosure's final body. Now the same formatting appends to one body. The body is compact before handing it to the retained widget, so the compact retained representation, text formatting, malformed-value fallback and widget protocol are unchanged.

Base: Extensions `0e23516704766f4eeed6b881172f91ef7ebafec7`. Verified strict indexed forward and reverse application.

19 native Analysis tests; three matching decoded frames from the normal packaged-worker test and three on the focused test opening a 1,026-block instruction panel (358,509 bytes of text). No process-memory or elapsed-time claim.

Repeat the focused test with `python3 check-instructions.py EXTENSIONS_CHECKOUT BEFORE AFTER` where each ready packages directory has the Analysis package.
