# Git history: construct the final column arrays directly

Extensions base `0e23516704766f4eeed6b881172f91ef7ebafec7`.

History presentation previously prepared a Vec<String> for graph cells and
panel metadata, only to convert it to an owned JSON array in Node::with.
Build the final array directly from borrowed record fields and move the
already formatted time string into it. The graph/panel still own their
display formats. Keep date formatting, column order, placeholders, Git
requests, actions, row selection, and SDK representation unchanged.

Apply with `git apply --check extensions.patch && git apply extensions.patch`.
`cargo test --locked -p extension-git`: 61 passed. Two separately packaged
`python package.py --package git --output DIR` binaries with different SHA
hashes produced 73 identical decoded protocol messages in the local fixture
(`python tests/wire.py --packages ROOT --wire`); both column variants exercised.
No elapsed-time or RSS measurement.
