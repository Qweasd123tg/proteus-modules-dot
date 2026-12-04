# Move model-facing file references into their final blocks

Exact Modules base `d552c43e8e3e021b3a32e82e9297be2a4ec0772b`.

Share the existing text-block ownership rule in the OpenAI and Anthropic FileRef
paths. The path display, absent or empty file content, separators, type and role
stay identical. Anthropic's formatted reasoning summary also moves its existing
String into the final text block instead of copying it through serde_json.
No change to streaming, transport, providers, permissions, or storage.

Native exact before/after production adapter request tests: 10 each, including
Anthropic and OpenAI ordering and file-content checks. An additional production
Anthropic builder probe verified identical full wire digests and exact message
JSON for all five inert Unicode/empty/absent sizes. Two synthetic ~512 KiB
fields: allocation volume of request building 2,101,946 → 1,052,825 bytes.
That is gross allocated bytes in the measured stage, not process RSS or peak;
serialization and real provider transport are excluded. Strict both-order
queue preflight; no API request or Portable build.

Применение: git am 0001-modules-model-owned-file-reference.patch
База: d552c43e8e3e021b3a32e82e9297be2a4ec0772b
Коммит: ef01ea1a21b95fac9b2850d388426d0c17181c35
Дерево: 5bdd6e896d686b8fc187598c7136f17ef2de1a76
Компонент комплекта: modules
