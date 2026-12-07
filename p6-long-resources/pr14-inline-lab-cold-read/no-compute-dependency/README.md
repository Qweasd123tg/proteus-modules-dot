# P6 / PR14 lab: cold read does not require an installed compute worker

This is the historical no-SessionId P2 lab and the existing inline accepted
result, not a production external artifact API. A native Core lab controller
built with the existing build-pinned fixture feature wrote one synthetic
aggregate through the pinned real SDK RecordStore. The fixture wrappers were
read-only, had compile-time digests, and delegated only to the exact already
built native arithmetic implementation. The input was [-12, 7, 7].

A fresh process used identical pinned host bytes from a second installation
with neither compute fixture. Its show returned identical accepted bytes
on SQLite and JSONL. A control run for a new event in that bare installation
failed on the actual missing-approved-fixture check before a compute launch
would be admitted; no accepted receipt was emitted by the control.

This shows the cold inline read does not depend on the compute worker being
installed. It does not count attempted/started child processes, test lost
ACK, introduce a product-owned external reference or exercise production
authorization. No tracing, independent storage API, network or Desktop.
