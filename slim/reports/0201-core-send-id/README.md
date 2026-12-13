# 0201: Core — one owner for the active send ID

Base: Core `fc1ddced02f26048d2e0145048ed88f2109f5763`. Standalone; also verified in either order with #0199. Product: +7/−10. The tracker now owns the active ID for both primary responses and cancellation; a continuation publishes its ID only after all sends are written. Public contracts unchanged.

On Rust 1.100.1: six existing tests and one differential fixture of 29 cases, twice per side. Traces match byte for byte, including continuations, different receipt orders, partial send failures and cancellation. See [trace](before.jsonl) and [source and apply/reverse evidence](preflight.log). The fixture runs actual Core turn, messaging and mailbox sources with scripted local child I/O and cached dependencies. It is not a complete Core build and does not start AppServer, spawn a real child or contact a model.
