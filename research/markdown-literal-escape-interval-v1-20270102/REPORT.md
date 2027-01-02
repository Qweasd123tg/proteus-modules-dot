# Literal LF multi-block projection: retain exact escaped-block interval from existing sizing proof

SOURCE GO / native and performance HOLD. Proteus-harness/Proteus-desktop-extensions base 7d8670ebdbdefbab326f9bac4c214ce446e99bb3; AGENTS {"root_blob":"0b60c1cd54503b7dcfc8ff313a39a32ea2e43877","package_and_src":"Both AGENTS.md paths returned 404 at exact HEAD.","required_future":"cargo test --locked -p extension-markdown-render"}. [{"path":"packages/markdown-render/src/inlines.rs","blob":"c70d1c6b02841a41332900eb4242c954bf9dbc3b","old_bytes":146764,"old_sha256":"800c684bdc90c43413343584027d646cd0fa32b66f517a9402dc1d0764ff11d6","new_bytes":150304,"new_sha256":"2990297150803ef4d8a617490ebebd2b007cc5985915be84c32146644476cc54","patch_bytes":6173,"patch_sha256":"a3536c81551fff70724f2b2f5a29c277fa3b0c507d563ad191bb9dd776155779"}]. Four exact fwd/reverse hunks independently verified.

- literal_lf_projection::<LITERAL> already admits every nonempty block by literal_expansion(text); that contract returns Some(extra) only after complete grammar. For TEXT, the exact only encoded byte classes are &, < and >, adding 4, 3 and 3 bytes respectively. Therefore extra=0 implies no escaping replacement, and direct append(text,closing) is exactly identical in content/capacity request with the previous escape::push(text,closing) in the fully sized output.
- Both the LITERAL sizing and emission enumerate clones of the same immutable `parts` iterator after splitting literal double LF, trimming leading LF on each part and filtering empty parts. Heading projection returns the same borrowed label and tags in sizing and emission. The first positive expansion initializes interval.start; every positive expansion advances interval.end=index+1. A block outside the interval necessarily had extra=0 (not inferred from spelling). Inside the interval always run the same escape::push, even for an intervening zero block; no lost escaping and no altered proof/fallback.
- The ATOMS and PHRASES sizing still traverses exactly the same reverse split and grammar. Added enumerate does not change the sequence, and MODE != LITERAL never modifies escape interval; render branches precede the range check. All size arithmetic, LF/separator framing, `phrases` admission, output capacity, errors and GFM fallback order remain unmodified. Integer index+1 cannot overflow: every filtered item contains at least one source byte.
- Interval lives only in function stack; no heap bitmap, cache ownership, public ABI or new retained state. Additional per-block bookkeeping and range comparisons are ordinary/dense costs; no claim optimizer removes them until release measurement.
Independent peer verified pinned escape.rs short/long TEXT encodes only &,<,> with positive expansion, admitted zero-expansion exact copy; full sizing covers reserve, immutable enumerations and heading/trailing LF preserved; ATOMS/PHRASES reverse proof and fallbacks unchanged. No grammar or output policy changes.

## Source scenario
{
  "source": "192 blocks: 191 ordinary paragraphs each repeated exact 1,769 bytes plus LF LF; final escaped paragraph 18 bytes. Native Document currently selects first 128 cuts for paragraphs larger than 1,536-byte target, then final 64-block widget.",
  "source_bytes": 338279,
  "tail_source_bytes": 111591,
  "tail_blocks": 64,
  "old_second_escape_pass_bytes": 111465,
  "proposed_second_escape_pass_bytes": 18,
  "omitted_second_escape_pass_bytes": 111447,
  "percent omitted of second-pass examined text": 99.9838,
  "unchanged": "All proof/parse bytes and all authored output copies still occur. Not a RAM, FPS, or application-wide time claim. The pathological large-tail incidence is unmeasured; after budget exhaustion streamed tail can grow without new cuts, a meaningful actual stock route."
}

## Tests / gate
- Added direct exact GFM parity and test-only byte counter for no escaped block, single escaped first/middle/last, sparse escaped heading, two extremes with intervening clean block (must still inspect entire interval), and dense all escaped. Vary LF gaps 2/3/4 and trailing 0/1/2 LFs; Unicode and soft wrap.
- Added explicit unchanged literal rejection for entity, raw tag, unsupported heading and hard break; no escape grammar change.
- Added actual Document mount fixture with 129 children; last HTML equals pinned GFM for exact tail; independent count only the 18-byte affected block. Existing test suites for styled sections, independent formatting and fallback remain applicable.
- Independent peer must verify strict preimage/postimage and test source expectations before any phase. Required A/B actual `Document` render, warm update after full section budget, small 2-block no escape/one escape, first/last/mid escape, dense all escapes, two far escapes (interval covers all), large clear/late escape and styled fallbacks; record requested peak, retained allocations and final HTML byte parity, timing A/A+B and release code. Need ordinary no-escape/dense adverse gate, no product acceptance without native.
Independent against exact base inlines.rs; overlaps possible older inlines patch candidates and must independently rebase/retest if composed. No implementation or test execution, build, publish performed.
No run/build/app main/pin changes. Draft only.