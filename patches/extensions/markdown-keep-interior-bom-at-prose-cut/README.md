# Preserve warm Markdown results when the retained cut starts with an interior BOM

Move no parser policies or source acceptance gates. If a previous prose cut
would make an interior U+FEFF the first character of a standalone parser
slice, use the existing whole-document path. U+FEFF at actual document start
has the original behavior. Other retained cuts, reference precedence and
renderer protocol/ack are unchanged. This only keeps repeated/streamed results
in agreement with the same worker's fresh parse, not a rewrite of its Markdown
semantics or a claim of faster streaming.

Before the guard the new native regression fails because identical source
changes the earlier render (e.g. late definitions/heading). Native unit suite
61→62 passed. Across 855 sources three acknowledged requests each, 5,130
frames/side: all 1,710 first-render frames exact; only 18 repeated View roots
(nine inputs) change, each to exact first-render root bytes. All 2,565 Done
frames and View envelope fields match. 96 actual append/edit sequences matched
an independent reopen with the same source. Legacy controls: all 24 cold and
18 nonaffected re-renders exact; six interior-BOM cases stable. Covers LF,
CRLF, CR, actual document-origin BOM, tables, late references and closed fences.
Separate no-interior-BOM unit control continues parsing only its retained tail.

Применение: git am 0001-markdown-keep-interior-bom-at-prose-cut.patch
База: 4cf29295e66296290d2fa672482c071ce99249d9
Коммит: 70d4d35f085909d7d120726dfd28f7c92a89b30c
Дерево: c809c7a349d7e01e5b951b6909794c7f50181cce
Компонент комплекта: extensions
