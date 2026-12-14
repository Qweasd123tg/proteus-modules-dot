# 0264: One ownership rule for OpenAI schemas

Base Modules `62165750859f43c98e03f29c62f084814589ee6b`. [Patch](../../ready/0264-openai-share-schema-ownership-rule.patch). Product +11/−15 (−4).

Share clone-or-move across response, input and output schemas. Repeated encoding uses retained history; the one-shot encoder can move the output schema instead of copying it. Keep absent/null/boolean/object/array values, exact wire order and explicit strings. Source hunk round-trips on clean Modules and on the tested #0245 + #0250 stack; apply against the right preimage when using index checks.

Focused native Rust: 15 existing tests and a 1,152-case matrix across four encoder variants and three modes (9,216 successes and 4,608 expected failures, paired outputs equal). 192 ownership checks confirmed movement of the original output-schema buffer. Included repeat retained encoding, failing inputs and distinct JSON schema shapes. No live provider request, HTTP fallback execution, or RAM claim.
