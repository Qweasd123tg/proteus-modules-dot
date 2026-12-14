# 0255: One checked Storage snapshot lookup

Base Modules `62165750859f43c98e03f29c62f084814589ee6b`. [Patch](../../ready/0255-storage-remove-snapshot-lookup-forwarder.patch). Production +9/−12 (−3).

Remove the private State forwarding method and call the existing checked snapshot lookup at all five remaining sites. No change to the lookup implementation, snapshot identity, FIFO, release policy or transport.

Six exact hunks across two files. Focused native Rust with the actual five branches and actual hashlink/lookup: 9,600 identical observations including valid/absent/mismatched handles, callback errors and trim signals. Page assembly, Conversation, disk and allocator trim were fixture handlers. No whole-worker test or memory measurement.
