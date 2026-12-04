# Reuse the existing identity after an exact verified blob match

Modules base `d552c43e8e3e021b3a32e82e9297be2a4ec0772b`.

An existing content-addressed packed JSONL payload is already hashed by its immutable borrowed BlobIdentity before looking it up. Storage still checks the manifest, verifies the checksum of every distinct physical chunk, verifies its dimensions/order and compares it to the requested bytes. Only when the entire observed body aliases the immutable requested slice, at exactly its full length, use that same prior digest against the lowercase manifest digest. Retain the original digest of observed bytes for prefixes and differences; leave ordinary read and fresh writes untouched. The body hash goes from two to one on this exact reuse path. No security/read validation or wire schema is changed; no wall-time claim.

Targeted native session-storage suite using matching warm dependency artifacts: 133 tests each before/after with one existing ignored test. Native cross-case checks include exact repeated physical chunks, a shorter proper prefix, same-length different contents, noncanonical digest, changed/missing chunks, existing JSONL line bytes and identical touched file lists. Nothing is copied from a production profile.

Применение: git am 0001-storage-existing-blob-use-matched-digest.patch
База: d552c43e8e3e021b3a32e82e9297be2a4ec0772b
Коммит: 4359c55e738150356a1d12e2b525855809d2b951
Дерево: ca1f841a62aad22ab3033a94a55180b3e25c6f63
Компонент комплекта: modules
