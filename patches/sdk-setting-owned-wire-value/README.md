# Extensions SDK: move the setting value into its outgoing message

Base Extensions `0e23516704766f4eeed6b881172f91ef7ebafec7`.

The SDK needs a compact pending copy to preserve optimistic values and
acknowledgement handling. Keep it. For the synchronous stdout message,
move the original JSON value into the existing envelope instead of
serializing it to a second tree. Borrow the session address for this
envelope, rather than making an extra temporary string.

Admission, count and byte budget, pending memory compaction, field and route
identity, acknowledgements, and frame contents are unchanged. No production
performance timing. Apply with `git apply --check extensions.patch` then
`git apply extensions.patch`.

`cargo test --locked -p proteus-extension`: 82 tests and 1 doctest, including
a 192 KiB value with deliberately oversized spare capacity. With #1151:
83 tests and 1 doctest, both patch orders yield the same tree.
Separate Mode ZIPs from `python package.py --package mode` produced 12 matching
decoded fixture messages, including two setting submissions.
