# Extensions SDK: decode in-buffer NDJSON without a temporary line copy

Component: Extensions SDK. Base c21fb7d68a1240c49b362f664eca7cd6dbf83619. B174 exact active Extensions tree 0c51e07f51ef9a8ac619c193a099089c2294cd1a (33 patches). Standalone apply, planned order and opposite order, and candidate removal all passed (coapply.log). Exact composed tree 728a3d254cb1ccc7b1691e4cff9dd217e3dbb989. No published change, protocol, public Rust API, or ABI change.

A frame contained in the current buffered input previously went through one temporary Vec before serde_json. The SDK now searches only through the admitted frame-size window, borrows the complete line directly, then consumes its bytes. Long frames start with one bounded copy and continue with the same limited read-until path. Admission still occurs before decoding; the same permit lives through the handler. No extra buffering, protocol field, or parser error policy. The explicit memchr dependency is already used by serde_json and pinned at 2.8.3; no changed versions or new registry package. Cargo lock resolution passed offline and locked.

Modeled reader at 8 KiB, release Rust 1.95 and identical Cargo release serde/memchr build for both arms, 23 interleaved samples, median end of frame+JSON parse only. Full UTF-8 frame length includes delimiter. Timings do not include IPC, handlers, view frames, FPS, RSS or an application startup; no claims for those.
* 64 bytes, 25,000 frames: 309.7 -> 281.3 ns/frame; calls 175,000 -> 150,000.
* 256 bytes, 25,000 frames: 372.2 -> 330.4 ns/frame; gross requested bytes 21,550,000 -> 15,150,000.
* 2,048 bytes, 7,000 frames: 978.8 -> 754.0 ns/frame; calls 49,000 -> 42,000; gross requested 31,122,000 -> 16,786,000 B.
* 6,000 bytes (mixed buffered/spanning) 2,112.1 -> 1,840.9 ns/frame; 9,000-byte case spanning the buffer 2,981.0 -> 2,735.6 ns/frame (interquartile spans overlap). 65,536-byte case essentially unchanged, 20.3 -> 19.9 µs/frame, overlapping spans.
* Allocation meter is gross traffic, not peak live bytes. Short frames save at most one intermediate request each. Mixed build using debug-only rlibs showed slower decode; scalar no-dependency variant also slowed 256/2,048-byte cases. Both are negative controls, not release results.

23,292 parser/budget/buffer boundary observations match including consumed cursor, parser and limit errors with finite buffers (release-meter.log). Separate native SDK unit 101/101 original, 102/102 changed, and the official modern native ACK tests passed both arms. Local inert process differential wire.py: 557 identical raw stdout frames and matching stderr across four scripts (247 ACKs; 244 burst, exact 16 MiB, cap+1 and final frame without delimiter). Malformed JSON and invalid UTF-8 retained the exact diagnostics, cap+1 did not admit a render. SDK tests cover oversized admission error, CRLF, truncated/final EOF, short buffered borrowing, parser and process contract. Dependency edges/diffs are included in the candidate.

Применение: git am 0001-extensions-decode-buffered-ipc-frame.patch
База: c21fb7d68a1240c49b362f664eca7cd6dbf83619
Коммит: f60d3f6fad2945f0c660d206f5289508c6ea76ad
Дерево: df12e3f451c2730b717b0325b0080dfc8a31b433
Компонент комплекта: extensions
