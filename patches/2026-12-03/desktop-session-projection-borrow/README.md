# Desktop: one serializer, no terminal metadata clone

Base: Proteus-harness/Proteus-desktop `59b0a7d7521104f83038d99b46d8a9c2cfae42b8`.
Result tree: `150df1d3f36287d0750ec91b503f5bf5375cacea`.

- Delete `serialize_config`: it was a private duplicate of `serialize_shared`. Session configuration, tool rows and subagent rows now use the same serializer for optional shared payloads. Extension subscribers still receive the same JSON values, including `null`.
- Simplify terminal completion: a terminal reference is decoded from the existing metadata by reference instead of cloning its JSON subtree and decoding that copy. Valid terminal metadata supersedes a previous binding. Missing or malformed metadata still leaves that binding alone. Raw metadata stays intact.
- Keep the transcript's ownership boundary and the extension protocol: immutable projections remain shared; no change to runtime execution, bindings in Core, authorization, storage or the public schema.

Apply from the Desktop repository: `git am /path/to/0001-share-session-projection.patch`.

Proof: clean `git am` reproduced the expected tree. `git apply --check` also passed on top of the Desktop patch from Dot #1292. A native isolated probe compiled the original and updated serializers and completion functions with the Desktop Contracts/Serde artifacts: 2 session state cases and 24 terminal projection cases produced byte-identical JSON.

No claim about overall RSS, latency, or Portable packaging.

Native Desktop suite with stock Files manifest: 1 passed; 0 failed; 0 ignored
1 passed; 0 failed; 0 ignored
1 passed; 0 failed; 0 ignored
1055 passed; 0 failed; 2 ignored.
