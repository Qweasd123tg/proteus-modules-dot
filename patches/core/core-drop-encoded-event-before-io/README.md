# B63: don't hold a decoded EventEnvelope while appending its encoded JSONL

Exact Core `5f47abc619b0086c0a09ab52d82eb2e65f59977a`, one hunk in `crates/proteus-core/src/core/event_store.rs`. No matching active queue owner; the candidate strictly applies to both the exact base and a copy of `b63start-core.index` (see `coapply.log`). No actual queue or checkout changed.

The JSONL sink receives an owned event. Once its complete JSON byte vector exists, release the decoded owner before the ordinary file open/write/flush awaits. The same bytes and terminator are appended under the same path lock. The parent mkdir still precedes encoding and errors remain on their original paths. Lock lifetime, buffering, opened flags, output schema, filter and fanout, access and durable write order are unchanged. This does not remove serialization, eliminate Fanout's independent event for another sink, or prevent the old/new representations overlapping during encoding itself.

The 4.57 MB native bridge compiled the exact before and after event store, compared real append files for an empty event, Unicode/escape/NUL and 256 KiB text, and compared actual OS failure chains at mkdir and open. The existing fanout first-error/delivery-order and canonical path alias gate tests passed on both sides; the PathGates test also passed. The private I/O boundary runs the exact append body with controlled await/open/write/flush and confirms lock ownership through the operation, identical bytes and identical errors injected separately at parent/open/write/flush. **7 tests passed.**

In the controlled successful append with a 1 MiB string, additional Rust heap alive at the start of open/write was **3,147,350 → 2,098,710 B**, and at flush (including the fixture I/O buffer) **4,196,294 → 3,147,654 B**. The typed source's 1 MiB string is consistently gone at those awaits, within a tiny executor accounting difference. Early failure still peaks during encoding; no meaningful early-failure peak, allocation-request count, speed, process PSS/RSS or full-app claim. Full Core, live app clients and Portable were not run. No publishing.

Применение: git am 0001-core-drop-encoded-event-before-io.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: 3c9340ecb76d2dd84e0d447492b94faae8fe3b64
Дерево: fbf011b3ed09b8bec5fbc91b3142ed0eba2ad894
