# B77 Core: count Unix context paths without formatting them

Base 5f47abc619b0086c0a09ab52d82eb2e65f59977a. The Context/FileRef size estimate used a custom formatting writer to get Path.display() UTF-8 length. On Unix that display is lossy UTF-8 over OsStr bytes: ASCII goes directly to length; each other chunk contributes its valid byte length and one UTF-8 replacement for a nonempty invalid portion. No normalization, path resolution, string allocation or content/policy changes. Non-Unix uses the original formatting-count helper unchanged.

`./run.sh` compiles both exact Context summary implementations using matching warmed Contracts. 3 tests passed, 2,065 paths byte-identical against actual Path.display() across Unicode, controls, NUL, separators, deterministic malformed Unix byte sequences and long invalid suffixes. 7 synthetic whole-fold shape pairs output identical summary bytes and zero Rust allocations both ways. 41 interleaved repetitions per shape: 8,192 rows mixed paths, text and tool JSON 1.258→0.910 ms; 8,192 Unicode-heavy 0.659→0.320 ms; 8,192 synthetic mostly-ASCII long invalid paths 5.294→2.938 ms; 50k mixed 7.939→5.582 ms. This times the isolated complete summary function, not an app/HTTP/frame or memory result. Unix verified locally; non-Unix fallback kept as original, not run.

The alternatives adding `Path::to_str` and an ASCII-only shortcut before the formatter were not selected: long invalid paths can pay a duplicate precheck before falling back. No full Core or platform release build.

`./coapply.sh`: strict standalone, B61/B77 both orders and b77start projected queue. This lane did not publish.

Применение: git am 0001-count-unix-display-path-bytes.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: 351004f9800c366cb7522d715d473891f67d6077
Дерево: 8c9eda7c85f72c4b1a5b4742e4419fab5ff8d9af
