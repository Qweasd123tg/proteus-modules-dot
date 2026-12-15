# ARCH190 Core #0922 — remove the synthetic display-cache codec choice

Core original `438d692256c7ba7816752ce707d71127a6ceed73`; Dot archive
`0125b83fbd60c4d2c596d616cecbf3ccc89584c7` through Core #0916 (85 Core patches,
excluding #0631; existing split variant and separately checked optional HBO
fixtures retained). `candidate.patch` SHA-256
`634f30ae8244857da896cf50724b9087e8ecc43e33f3d2ed1128848d822cb2e9`.

## What disappeared

The only accepted packed format was already `deflate_v1`. Returning
`Encoding::DeflateV1` from that reader and synthesizing `Encoding::Json`
for a singleton hid the two existing, dissimilar validation routes behind
another dispatch. The private enum and fake JSON decode now disappear.
The existing singleton reader verifies the content key and returns the same
owned Value directly. The packed reader returns only the frames; the packed
leaf owner bounds inflation, checks the exact decoded length, parses JSON,
and verifies the leaf hash. Generic pagination just chooses the real source
and checks typed rows as before. **+25/−42 source lines, net −17**, no files
or dependencies added to product.

The physical pack shape, version key, count, total/hash/width bounds, and
manifest ranges are unchanged. The order stays physical pack validation,
only overlapping leaf inflation, exact byte length, JSON parse, logical
hash, Vec type/row-count checks, visitor. A singleton is still hash-checked
once as it is read, not reinterpreted as deflate. The same raw/inflated data
is released before hashing; packed grouping, compression and pack publication
code are unchanged. Cache misses and refusal to visit further remain misses,
not accepted projections. There is no change to authorization, storage
contract, source selection, canonical journal, or atomics.

## Exact Git evidence

19 tested trees, both insertion orders and exact candidate/full-stack reverse;
strict whitespace checked. The fixture/replay scratch directory uses alternate
Git objects, so original Git refs/workspaces and remote are untouched.

| Input | Before | After |
|---|---|---|
| historical stock | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `66557eb7e745ec529b94e555dbdf27612fd4779f` |
| latest stock | `7b87982e7c0ffe4a26130b460ee4e1d23c0de52b` | `45e57849c7eafe14f7d95e080c4019605ed086fe` |
| historical +85 | `eed1738c812d3fe25a46c12b627b1a109ab4ed94` | `f0ba1a5b606698a958686c2c181cde17e1f9b09e` |
| latest +21 pending | `e809c00f429c4cac11873a76f9cb3f53171d4464` | `4651c32834f94b33e1e3666b15cab47145983e07` |

`equal-untouched-program.tsv` pins before/after identity of the untouched
caller/owner, physical pack shape+hash, pack bounds/writer, overlap calculation
and typed callback tail. `fixture-receipts.tsv` pins exact production
sources for the parser fixture; archive+85, current stock and current+21
are each byte-identical peers on the compile inputs per A or B.

## Focused native proof

Rust 1.100.1; exact entire product page and pack modules, real miniz and JSON
codecs, real digest implementation and transcript/storage DTOs. The exact
parent cache read/write/digest functions and checked-page route are compiled
with a synthetic memory-backed storage responder. This exercises page writing,
retention and page selection, but not transport/process failures, real JSONL
or SQLite, header admission, a full Core binary or GUI. No whole-app memory
or latency claim.

8 native tests on each of 8 variants (4 shipped, 4 additional). 6,792
paired byte-exact A/B comparisons; 1,698 ordered records
per trace, 356,368 bytes, SHA-256
`7132410cc284052b673074d00870bfed19a9459c31f432203b1837842aaae237`.
Synthetic 0–900 rows; recent checked, ordinary, packed/singleton, empty,
cross-page and invalid range, no repeated physical reads, cold and warm
writes, typed data order, digest/length disagreement, missing objects, and
visitor refusal. The traces include manifests, normalized result digests plus
exact physical access order; negative controls make either branch reject
known valid content. Both test-only controls were caught. See `native.log`, `sample.wire`,
and compiler logs, along with `verify.py` and `run.sh`.

No GitHub writes.
