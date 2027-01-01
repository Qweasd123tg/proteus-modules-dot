# JSON Render: use one lookup for present optional style values

The visualizer checked presence and looked up the same field again for every present size, direction, gap or tone. Lookup once and validate the borrowed field. An absent field continues to be accepted and explicit null remains an error. Exact error type/order and input key order unchanged. No schema, wire, dependency or lockfile change. Base c21fb7d68a1240c49b362f664eca7cd6dbf83619; standalone and both orders with 34 active Extensions patches pass; removing the candidate restores tree 728a3d254cb1ccc7b1691e4cff9dd217e3dbb989. New tree ae6b228fa45cd686cac5c612a2b5fff0dcd8646d.

Locked/offline Cargo release JSON Render: 9 built-in tests pass each variant, independent native before/after processes produced 251 byte-identical ordered frames across two protocol-4 modes (83 inputs each and 83 render_done ACKs in negotiated mode). Inputs include ordered/reordered named maps, nesting/tabs, 2,000 total widgets, markup and SVG, dangling/repeated IDs and cycles, unknown fields, unsupported plain style, malformed JSON, explicit null, booleans, numbers, arrays, objects and supported/invalid style strings. Exact worker stderr also matches. Private Cargo cache uses existing locked roxmltree 0.21.1 checksum f1964b10c76125c36f8afe190065a4bf9a87bf324842c05701330bba9f1cacbb; no dependency was added or widened.

In-process release stage, same locked dependency rlibs, alternate before/after order on every iteration; JSON tree cloned outside validation timing. 240 styled text widgets (501 pairs) 42.365 -> 32.199 us for validation, 167.888 -> 156.882 us for parse+validate. At 1,999 styled text widgets plus enclosing stack (301 pairs), validation 393.318 -> 288.339 us and parse+validate 1,393.501 -> 1,285.744 us. Unstyled large control overlaps baseline (209.631 -> 212.097 us validation). Scope is local validation, not full app FPS or memory.

Negative control: rejected-index only changed Map::remove to swap_remove. Locked serde_json with preserve_order already delegates to swap_remove, so both binaries were byte-identical; no optimization and not included. The current candidate only touches packages/json-render/src/catalog.rs.

Применение: git am 0001-json-render-style-check-once.patch
База: c21fb7d68a1240c49b362f664eca7cd6dbf83619
Коммит: 4e22a9b473d292f5b232dfa5825a47ac90321bdb
Дерево: e4ddcb423fbd1b684ba25f6989b740f1e38a4cf9
Компонент комплекта: extensions
