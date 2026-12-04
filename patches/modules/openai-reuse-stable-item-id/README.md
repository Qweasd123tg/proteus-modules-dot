# Reuse the message ID from the OpenAI SSE item registration

For a completed supported output item, the translator looked up or created its stable MessageId, then rederived the same key and probed the same map again to attach the ID to an emitted completed message. The existing Entry supplies the Copy value directly. Preserve registration, phase admission, error ordering, raw terminal fallback, provider IDs, positional fallback and tool-call aliases. Two line substitutions; no new helper/type/branch or permission/contract changes.

Exact Modules f7e3f0b3b656a3a70816d06605504eb021b2f8bd; clean apply and 15 native checks in both builds via the warmed lock-dependency source bridge (14 unchanged adapter checks plus independent differential fixture; the Core integration and actual HTTP/Portable were not run). Inert streaming replay includes the checked-in Codex commentary/final response with matching stream deltas, missing/nonstring/empty IDs, same supplied key and positional fallback, a completed tool-call representation (never executed), and invalid phase/unknown/empty reasoning. Nine complete event traces matched byte-for-byte after first-occurrence numbering of random canonical UUIDs with their equality relations intact. The fixture also directly checks delta -> completed -> terminal IDs.

On the checked-in response, ordinary first/second output_item.done requested one fewer allocation: 29/3,208 B -> 28/3,194 B and 28/3,032 -> 27/3,023. Fallback positional fixture 27/3,154 -> 26/3,140. Invalid phase, empty string ID (no string allocation before) and no-completed-message control have unchanged allocator counts. The second key lookup is eliminated irrespective of ID length. These are allocator/reallocation requests of translate() for one event, not speed/peak/global RAM. The A/B probe is private and not part of production.patch.

Применение: git am 0001-openai-reuse-stable-item-id.patch
База: f7e3f0b3b656a3a70816d06605504eb021b2f8bd
Коммит: fe0c99139d237266720db144bdfcb19dc51fdb64
Дерево: 33b01e3ccbb9d6d1ad5ed3af9342351d616b2cce
