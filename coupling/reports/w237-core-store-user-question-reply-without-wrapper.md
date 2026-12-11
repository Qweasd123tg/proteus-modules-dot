### Core: the pending question itself needs just its reply sender

Source `Proteus-harness/Proteus-core@f274f531d8b9a5412cfb65a19e4f67d5b0c92201`; Dot inventory `729b47291acadb3c8df486a126f6dc135713087d`. No prerequisite at this revision. Patch SHA-256 `d168e597bf0b66ca8891b81084df4ca8b48d6937e9ab62e60bacd3f912cc31b2`.

The private AppServer map for pending user questions wrapped a single Tokio oneshot sender in a separate type with no other data, behavior, or caller. It now stores that sender directly under the question ID. Registration, explicit completion, and shutdown no longer construct/unwrap a placeholder record. This is the user-question queue, not the approvals subsystem. The channel, generated IDs, event ordering, send/drop behavior and timeout are unchanged. No speed or RSS gain is asserted.

Native Rust 1.95.0 with pinned Tokio 1.52.2 and uuid 1.23.1: exact production question forwarder, registration, resolution, bulk settlement and watcher, actual request/response types with inert request-origin fixture, local broadcast event publisher. All four existing queue tests ran verbatim; three additional checks covered timeout and late reply, multi-question shutdown and no duplicate events, and failed publication with complete cleanup. 7/7 before and 7/7 after. Forward and reverse git apply checks passed. No complete Core, HTTP service, or GUI was run.
