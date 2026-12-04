Core decodes the cached transcript prefix's 32-byte history fingerprints into their final vector instead of a raw buffer and a growing copy. Existing size budget, exact order and duplicate handling, malformed alphabet/padding rejection, cache format and fallback are unchanged.

Native: 26 tests, 7,964 exact old/new/alternate structures or cache misses. For 125,000 synthetic fingerprints, requested allocations 12.39→4.00 MB and retained capacity 131,072→125,000 entries; decode peak unchanged there. At the 32,769-entry growth boundary peak was 1.75→1.05 MB. Renderer/app/Portable not measured; strict standalone and both queue orders passed.

Применение: git am 0001-core-decode-packed-history-in-place.patch
База: 5c110430ce62b1e57dc700294289ca44b0a2aef9
Коммит: 070b9a9b08c9429e26dd7fd90105119af7cefe9e
Дерево: b7e86adf1b5317f219cda57106746aab0dafffd6
Компонент комплекта: core
