# P6 / PR14 — one private owner for a cursor and its producer

The existing model stream used a model-specific implementation of the active
cursor, FIFO receiver, task cancellation and terminal retirement. The patch
moves that implementation into a private typed owner; the model adapter
still decides which events to send, what a terminal means, and how to map
errors. No new IPC method, registry slot or permission is introduced.

- Base Core tree `180f195eaf64ebf603a74774411f311f6e2fa391`.
- Candidate tree `f166638946d4d87a8ddca44fa2a2b65bfb17a3aa`.
- Patch SHA-256 `4e2ca5b5e44bcbb5486563e1ba2b5111dff720ce6bd261df03fa24e28a53beb2`.
- Model capacity remains 64 **items**, not a byte budget. Ordering, terminal
  and close behavior and the provider's separate acknowledgement queue
  remain unchanged.
- The non-model witness sends typed measurements locally through the same
  code. It confirms ordered terminal retirement, then fills a one-item
  queue, observes the second send pending, and closes the owner with the
  producer still blocked. This is not a new product non-model transport or
  evidence of durable independent artifacts.

Apply after the [P5 no-subscriber patch](https://github.com/Qweasd123tg/proteus-modules-dot/tree/1136840c837cf3a56f5b38e1bf69d26edeb339f0/p5-extensions/pr12-skip-unsubscribed-settlement).
The forward and inverse trees and Rust formatting were checked. Native
filters and evidence are in the accompanying receipt; no GUI or full
Portable.
