# 0268-storage-cache-document

[Patch](../../ready/0268-storage-return-cache-document-before-wire-wrap.patch).

Base Modules `62165750859f43c98e03f29c62f084814589ee6b`. Production +25/−31 (−6). Cache reading returns an optional metadata document; the dispatcher wraps the wire response once instead of constructing the same envelope in six branches. Keep bounded reads, prefix and etag comparisons, both locator checks, and the distinction between a miss and a read/identity failure.

Two exact hunks. 28,672 A/B cases across both JSON map modes, using real files, UUID/etag/Serde and fixture storage identity/ledger. Bytes and ordered checks matched, including 304 hits, 19,536 misses, 8,384 locator failures and 448 injected hashing errors. No worker/integration or durability change.
