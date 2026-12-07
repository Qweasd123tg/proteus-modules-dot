# P6 / PR14 lab: read accepted inline result after controller exit

This is the existing experimental, no-SessionId P2 ExecutionLog/v1 path,
not the ordinary product or an external artifact API. A native lab Core
built from the exact historical tree in inputs.json and a real pinned SDK
RecordStore worker recorded an inline typed aggregate of three synthetic
integers. After the first controller exited, a fresh controller received
the same accepted receipt bytes on both SQLite and JSONL. A separate empty
binding had no receipt and left no state behind.

The provided runner uses two ordinary controller processes. It does not
trace compute launches, assert descendant teardown, test lost ACK or
demonstrate externally stored artifact retention. The source read path
and observed process/receipt facts are deliberately distinct. Production
owner issuance, idempotent operation recovery and an external reference
after restart still need their own acceptance paths.

Use the exact historical lib tree and SDK worker named by the inputs. The
runner is a lab receipt witness for a prebuilt pinned executable; it does
not build, authenticate user data, or require any network.
