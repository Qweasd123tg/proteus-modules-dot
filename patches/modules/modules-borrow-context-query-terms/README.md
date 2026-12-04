# Borrow Context Pack terms until the existing request owns them

Search spellings, ASCII case dedupe, cap of four, and fallback of exactly the
first 80 Unicode scalar values after trimming are unchanged. Keep slices of
the original input rather than one temporary String per selected term, then
let the unchanged typed SearchQuery allocate its own text where required.
No change to request schema, host routing, provider selection, authorization,
HTTP calls, additional loading, or metadata formatting.

41 exact native Context Pack tests passed on either side including an inert
host's ordered ProcessContextProviderInput metadata, provider/task parity,
per-query result limits, punctuation, case aliases and a multibyte fallback.
Existing pointer fixture verifies the slice refers to original storage.
Allocator probe in selector only: illustrative 11-character term 107→64 B;
64 KiB synthetic term 65,632→64 B, 2→1 allocator requests. No alternate real
provider traffic or claim of lower app RSS/latency; final request still owns
its text as before.

Применение: git am 0001-modules-borrow-context-query-terms.patch
База: d552c43e8e3e021b3a32e82e9297be2a4ec0772b
Коммит: 6eb891294c26d5b29a3195dd1f729cf03e1dc444
Дерево: 793d1fb27727baa2d05e1d5987e01757304ab32a
Компонент комплекта: modules
