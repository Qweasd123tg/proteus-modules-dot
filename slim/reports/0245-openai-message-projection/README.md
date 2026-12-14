# 0245: Project OpenAI history roles in one place

Base Modules `62165750859f43c98e03f29c62f084814589ee6b`. [Patch](../../ready/0245-model-unify-openai-history-role-projection.patch). Production +15/−29 (−14).

Decide the wire role, text type, and optional assistant phase once per history message. Remove two private mapping functions. Preserve role and phase spellings, ownership/move behavior, grouping, and special Context/Tool/Patch paths. No changes to network I/O, canonical contracts or provider configuration.

Exact input Git blob `11fa8a893851e16763ab0b2b1ac0eeb8757a13c0` yields the tested blob `cd6cc796bd5710d8287c68c9a86f64a2b4a04721`. A focused native Rust 1.95.0 harness directly called the exact `to_openai_input` before and after. All 3,840 cases matched in response bytes, error text and post-call state; 960 also used independent shape assertions. This includes parts and roles, phases, grouped blocks, history ownership, image errors, repeated tool IDs and compaction. Five Modules and eight Core content source blobs were checked. No HTTP/network or full model-pack/Core test was run.
