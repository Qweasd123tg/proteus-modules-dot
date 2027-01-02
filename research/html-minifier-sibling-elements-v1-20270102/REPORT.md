# HTML visual minifier: cache nearest sibling element class in ordered traversal

SOURCE GO / native+performance HOLD. Desktop base 413174aefabab1876ab9712aee37a784cf59a40e; AGENTS {"path":"AGENTS.md","git":"2ba36ac814f65b3e47ccbbf346c3a64173addcc7"}; file vendor/gpui-base/src/text/format/html5minify/mod.rs. {"source":{"bytes":40801,"sha256":"322ca9baff00eac56a052dda8c003bf0d0e5b823233eb15367a7d85127fcf25f","git":"2c3f3b3f44e1d73c6d6eb59dd0ec8c2d41fddfe4"},"candidate":{"bytes":45694,"sha256":"cde34e2f0b8e7b2e443b9e57b6ab12d5f3125d552befe00cdf91130bf82374d7","git":"de0fe94cc83694ae5a54325517f64251da24ba40"},"patch":{"bytes":7535,"sha256":"2b8a93eb37f15a1be7bd3d57c7481ec91fca52338bbc8272d426f2db474b87f6","git":"cd0c7b103d2da60773616e9764afd3ff081a0090","hunks":7,"additions":131,"deletions":10},"strict_forward":true,"strict_reverse":true}. Seven strict forward/reverse hunks independently verified.

Original Context::trim_left and trim_right repeatedly search prior/next Element through sibling text/comment/other nodes. The depth-first minify_children walk already knows prefix/suffix positions. Per-parent lazy scalar witnesses reuse disjoint searched spans, avoiding repeated long sibling traversal without materializing a table or changing minifier text/tag/comment/whitespace handling. Small parents (<64 children) keep direct searches. Actual legal HTML route confirmed; frequency distribution of long sequences in stock chats unmeasured.
- Context left=None retains old special parent block test then parent_trim_left. For left=Some(prefix), cache stores exact nearest Element class Option<bool> at previous queried prefix length. If new prefix extends it, reverse search of appended region wins if found; else prior exact Option is correct. A shorter prefix gets direct scan from zero. Some(false) remains an inline Element, not absence. Parent fallback on None remains original recursive behavior.
- Right cache stores previously searched suffix length and nearest element's suffix-relative inclusive remaining length/kind, or None if no Element. A shorter suffix includes the previous nearest iff its length is at least the remaining count; if no Element, any shorter suffix remains empty of elements. Otherwise it searches entire actual suffix again. Larger suffix falls back to whole search. Right=None still true without cache participation.
- Both witnesses share only the same parent's immutable child slice during depth-first minify_children; each parent's stack cache independent, descendants may query ancestor left through their retained Context and repeat same index. Actual production queries within each parent never move backwards. Explicit guards keep exact logic for other query orders. No mutation of DOM during these scans or observer callback; writer and recursive traversal order unchanged.
- preceding_whitespace || trim_left short circuit is unchanged. Skip-collapse branch, empty text, contains_code, preserve comments and tag-end scans of left/right, first-preserved-newline detection all untouched. No cache substitution for p/end-tag omission or any other scanning predicate. Every computed booleans identical implies exact original writer calls and bytes/error propagation, not merely a visually similar HTML result.
- Only local stack state with two Cells and one optional reference on Context, no dynamic allocation/new retained owner. Ordinary short parent uses same find_map with additional Option discriminant branch, requires native timing rather than claim no overhead. Large ordinary parent with all elements/text adjacent and repeated ancestor fallback also mandatory controls.
Independent peer confirmed complete parsed DOM, immutable same parent child slices, growing/shorter prefix and suffix reuse exact, Some(false) vs None preserved, first/last and ancestor recursion, preceding whitespace short-circuit, all output/validation/tag/comment modes unchanged. Actual pinned RcDom comments separate nodes; RichText actual route. No markup validation/policy changes.

{
  "widget": {
    "path": "src/declarative/widget.rs",
    "git": "72fbe36bec703bf77054b527138344799a0f0939",
    "lines": "933–946 typed RichText validation limits inline slots; does not normalize HTML."
  },
  "fields": {
    "path": "src/ui/extensions/declarative/fields.rs",
    "git": "9ef9b0b64d3dc2b782b9b540f328de19179152b4",
    "lines": "261–269 raw html forwarded to prepare_rich_text."
  },
  "rich_text": {
    "path": "src/ui/extensions/declarative/rich_text.rs",
    "git": "a290f0e62004feae5b9043aeea445abf89884731",
    "lines": "34–44 stock native TextViewState::html, 58–62 changed HTML set_text, 165–175 prepare."
  },
  "html": {
    "path": "vendor/gpui-base/src/text/format/html.rs",
    "git": "ac9e27da284977f0bc142e2c2aeac9c507abbec2",
    "lines": "102–105 all HTML parses use cleanup_html; 126–135 actual minifier. This is before HTML AST projection filters comments/Break, unlike discarded flow_position proposal."
  },
  "pin": {
    "path": "Cargo.lock",
    "git": "f9bb0e8eaa71a9b40f363e72ea5d7c982129a8d7",
    "html5ever": "0.27.0 checksum c13771afe0e6e846f1e67d038d4cb29998a6779f93c809212e4e9c32efd244d4",
    "rcdom": "0.3.0 checksum edaa21ab3701bfee5099ade5f7e1f84553fd19228cf332f13cd6e964bf59be18"
  },
  "upstream": {
    "repository": "servo/html5ever",
    "ref": "v0.27.0",
    "path": "rcdom/lib.rs",
    "git": "0018c8793698387239f5ef950efa738d071cfb6f",
    "lines": "190–197 merges only into last Text; 284–312 creates separate Comment nodes and append preserves intervening comments. Real parser legal text/comment runs remain sibling nodes at the minifier stage."
  }
}
{
  "scope": "Source logical sibling predicate visits only, no timings or memory claims. N text nodes alternating comments, no intervening Element within run.",
  "example": "For 4096 Text nodes and 4095 interposed comments (8191 siblings), assuming both trim directions queried, each text prefix/suffix scans up to its containing run; total old visits N*(2N−2) = 33,546,240. New monotone witness visits at most about 2*(8191) = 16,382 across that parent, plus constant cache checks. preceding_whitespace may skip left searches, so real count lower; one direction alone still quadratic versus linear. No claim about stock frequency."
}
One source unit test parses a legal real HTML DOM containing >64 siblings across nested parents, compares before/after witnesses against original direct scans in reverse and forward query orders, compares cached and original Context::trim(true/false) recursively for every parsed child, asserts at least two large parents. Not run.
Actual pinned native source build/rustfmt; complete minifier tests, byte-for-byte A/B minified output and final parsed/display output on ordinary HTML, arbitrary valid UTF-8, comments preserved and dropped, no-collapse and whitespace-pre modes, ancestor/first-child handling and hidden sibling groups. Long real rich-text mounted synthetic fixture, ordinary 1/2/8/63/64/65 and all-visible large parent controls, runtime CPU and allocation peak; no inferred application-wide FPS/PSS. No build/run/publish in source-only cycle.
No native build/run/pin/product branch changes. Draft only.