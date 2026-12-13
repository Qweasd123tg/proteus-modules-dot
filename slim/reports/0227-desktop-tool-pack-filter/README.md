# 0227 — One selection path for tool packs in settings

Desktop `784ffa11ba26cd473255d6d8e60df826ae03de1f`; SHA-256 `d1bbc9a0c7b951fe7bf8dd79f06063286ec38da5b8cef3767c67ac8fdaec16b4`. The first visible tool found by the existing membership and search rule is reused when rendering the rest. Hidden packs still return before allocating the deduplication set or rendering a heading. Empty search, visible order and duplicate names keep their behavior. Product +27/−28. Applies on its own and with #0217/#0222 in either order.

64/64 scoped tests before and after on Rust 1.95.0, all 4,608 outputs identical. In the matrix direct tool lookups fell 63,200 to 59,976 and owner checks 22,944 to 17,760, no growth per case. A separate probe covers 10,000 repeated names with matching, blank and missed searches. This is a headless test of extracted rules, not an FPS/CPU benchmark or full GPUI run.
