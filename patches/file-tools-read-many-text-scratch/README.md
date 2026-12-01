# File Tools: reuse read_many_files scratch and borrow decoded text

Modules base `0debbc8c8fdaee35da3306ce23794675bbb316d5`.

The batch reuses one byte buffer, and each validated UTF-8 prefix borrows
from it directly. No per-file owned decoded string is allocated. The
numbered path keeps its formatter. The scratch may retain its largest
capacity through the remaining files; it is freed before response encoding.
The limit + 1 read, strict observed EOF, UTF-8 cuts, containment, ordering
and response metadata are unchanged. No end-to-end RAM or latency claim.

Apply with `git apply --check modules.patch` then `git apply modules.patch`.
Native: `python scripts/test.py -p file-tools`, 35 tests alone and with #1156.
The added test checks that a large/small/large sequence borrows the same
scratch address with unchanged capacity across that fixture.
Packages: `python package.py --profile dev --package file-tools --output DIR`.
Extract both ZIPs, then `timeout 25 python verify-read-many.py OLD_WORKER NEW_WORKER`.
Nine byte-identical raw frames across eight read-only requests, including
numbered and unnumbered large/small sequences.
