# Reconciliation only: Dot #0724 is superseded on Modules 88752e1

Upstream `f4a30d7` switched the JSONL replay node cache to a bounded LRU. At `88752e1cf65040e5c4753a39fc2e8d2ee151ebba` it removes stale entries and refunds their recorded byte size before reading replacements, then evicts older entries until both the byte and slot limits fit. This implements the refreshed-entry accounting that #0724 was intended to provide. **No port recommended and zero new patches.**

Focused native replay of five #0724 witness groups on the unmodified current cache (direct Rust 1.95.0, native files, locked Core shared-block decoder and hashlink 0.12.2; representative text-message contracts, not the whole worker). Deliberately adapted only assertions for upstream's *new* stale-entry removal / LRU policy; the previous pre-LRU cache kept a stale invalidated slot and declined new entries at the slot limit. The same returned records, errors, real-file body counter and accounting checks were retained.

* Initial admission and two atomic inode replacements of a byte-identical 4 MiB node each remembered the current metadata (3/3 observations). Twenty-five reads after one replacement performed **one** checked body read, 4,194,304 bytes, not 25 reads. If the file disappeared during the verification re-stat, the read failed and stale charge was removed.
* Refresh at the 256-entry bound retained the new file stamp and reused the slot; a new neighbor entered through normal LRU eviction. Twelve replacements of a 524,589-byte node left a 524,589-byte charge, and a separate 1 MiB neighbor fit.
* Malformed serialized content, changed hash and subsequently missing files still failed as expected. Five tests passed; not a whole-project memory or timing claim.
