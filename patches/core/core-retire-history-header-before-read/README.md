# B100 Core: retire unused checked header sections before history I/O

Base: Core `5c110430ce62b1e57dc700294289ca44b0a2aef9`.
Strict standalone and both-orders against the supplied B100 projected queue:
`c40f965e1f6842bdb3aeb51483da60c7c816857a` →
`18a578641509fc99de212325103bcf503c8836c7`.
No shared checkout/source writes or publication.

`page_from_header` and the direct named full transcript read kept the whole
typed header alive while fetching, checking, and decoding transcript bodies.
Keep the same complete checked-header admission, then consume the checked
owner and carry only the transcript section plus fields actually required
for the reply. Drop usage requests, unrelated conversation/context index,
unused summary and tool map before cache body I/O. A thin checked-page
wrapper is removed because the existing `CheckedSection` handles decoding.
No omitted header or body validation. Named and stale reads, latest-source
checks after the body, corrective HEAD-fallback re-check, bounds, revision/base
metadata, content addressing and body errors remain in their original paths.
This is distinct from the saved startup/display view's prior header drop and
the held batch B99 archived preview observer candidate.

`./run.sh`: native optimized exact extracts of the changed cache/page routines,
full real packs and row/revision DTOs, with an inert store implementing the
read/write boundary. `source-parity.log` pins the warm DTO/storage hash
definitions to the fresh Core files. **17/17** tests, including **370** A/B full
and page outputs with byte-identical serialization/ordered request traces,
compressed and unpacked leaves, named/"stale display"/fresh routes, fetched
new named index behind a stale HEAD, rejection when source shifts again during
recovery, identical invalid unrelated header rejection, late malformed/missing
body and corrupt packed-object handling. No native transport, full Core,
full application, or Portable run.

One synthetic 5.51 MB header (16,000 saved usage requests and 2,500 tool
keys) yields **5,044,012 → 818 B** incremental live Rust allocation just
before the bounded transcript body read, and **5,043,948 → 678 B** before
the full named transcript's first body read. Preexisting fixture cache
arbitrarily stores `Value`; these signed stage observations exclude it.
Overall tested peak remained **38,130,625 B** in both because the prior
header decode dominates, and gross allocations are identical in each
pair. This is shortened retention across body I/O, not a claim of total
peak or RSS reduction, nor of reduced number of reads or faster codec.

Применение: git am 0001-core-retire-history-header-before-read.patch
База: 5c110430ce62b1e57dc700294289ca44b0a2aef9
Коммит: 9f958496d533f5987f2fcca231cda25780d52fb1
Дерево: 7b719d6b39cb5dc3dfb4d9aa9832dd7d9140a53f
Компонент комплекта: core
