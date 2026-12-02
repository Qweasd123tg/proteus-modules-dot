# Core Contracts: count bytes instead of buffering hook journal JSON

Apply core.patch with git am on e8cea0fb104def9c47df87f0ef50841b5f55cebc.
Verified result tree: a22742b731c5e85139f8ca56b2e366eddffe89d6.

Five length-only operations used the complete compact JSON byte vector only
to obtain its length. Use the same serde serializer with a counting writer.
Comparisons that use exact JSON bytes, hashing, lossless reconstruction,
size limits and both stored formats are unchanged. This does not make old
readers accept V2.

168 Contracts library tests passed, including counts with escaping, Unicode,
number edge cases and both structured shapes. In independently built debug
codec probes, all four outputs (small and large V1/V2) matched byte-for-byte
and decoded to the original trace. The 1,651,390-byte V2 record's additional
live heap peak while encoding fell from 13,206,594 to 9,012,290 bytes. Its
decode peak and the V1 encode peaks did not change. The probe tracks only
allocations made by this synthetic codec operation, not Desktop/worker
PSS, end-to-end speed or archive size. See ALLOCATION.txt.
