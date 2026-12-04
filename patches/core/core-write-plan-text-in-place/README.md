# B91: render the text assembly plan without staging owned lines

Core `5f47abc619b0086c0a09ab52d82eb2e65f59977a`; exact preflight `b91start-core.index`. **READY** in the human-readable `inspect plan` projection only.

The renderer previously allocates a String per line and for several joins, keeps all lines alive, then copies them into one String. The proposed formatter writes the same sections, separators, empty defaults and list elements into its final String. It accepts the same precomputed typed plan, does not change plan resolution, runtime/tool execution, checks, permissions, discovery or any JSON/SDK types. No trailing separator is appended; embedded line breaks remain literal.

- `./run.sh` compiles exact old/new renderers, Core plan types, and the exact `is_valid` query at this source pin using warm Rust dependencies. The unused editable-config and catalog objects are inert stubs. **3 native tests, 217 general byte-identical cases + 10 dominant-field pairs**. Include all source/selection/check states, missing model/config, empty and ordered list cases, multilingual/combining/emoji characters, invalid UTF-8 Unix paths and multiline fields ending with newlines.
- `rustfmt --edition=2024 --check render.rs` passes. `./coapply.sh` uses disposable Git index/object directory; no queued patches own this file; strict standalone plus exact B91 full queue `653b52ff2180` → `38fe40659432`.

| Typed plan text size | Allocations | Gross requested bytes | Local peak bytes | Median (µs, 18 paired rounds ×40) |
|--:|--:|--:|--:|--:|
| 910 B | 51→6 | 4,126→2,898 | 2,724→1,472 | 1.72→0.71 |
| 3,170 B | 140→8 | 14,685→11,730 | 8,571→5,888 | 6.39→2.12 |
| 34,058 B | 1,352→11 | 165,751→94,162 | 91,205→47,104 | 83.25→22.50 |
| 113,786 B | 4,524→13 | 573,889→376,786 | 314,653→188,416 | 298.09→77.28 |

Trade-off: the final String can retain more capacity than exact join (e.g. 47,104 vs 34,058 B). The in-tree CLI prints it immediately. An isolated 64KiB profile or command field can cause geometric growth and increase gross realloc-request volume (profile 141,322→197,031 B), while the measured construction peak still decreased in all ten dominant-field cases (profile 137,084→131,262 B). These results support deleting the duplicate full-line owner, not any whole-app RSS/PSS, compile speed, or whole CLI latency claim. No full Core build/link, provider, actual command execution, or publication.

Применение: git am 0001-core-write-plan-text-in-place.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: ee2b971cfbd4dcbc0073d992157d58ec30cd4992
Дерево: b55223acdb086964d14b58a1a7d3eac408fe325f
Компонент комплекта: core
