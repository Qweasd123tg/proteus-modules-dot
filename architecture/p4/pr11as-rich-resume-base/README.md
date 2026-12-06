# P4 / PR11as: Verify the sealed base with richer source data

The earlier cold path used text and a saved setting. These native witnesses use real synthetic stock storage writes, seal the resulting base and then make the source folder unavailable. The checks compare the stock typed state, not a replacement assembled by the test after export.

- Nonempty model-context and usage projections must survive the same stock Resume fold.
- A real content-addressed attachment's canonical reference and exact payload must survive together.

The witnesses do not prove that the normal Desktop or model consumer can serve a closed donor's historical attachment, that all ordered legacy journal/audit facts are retained, or that the normal launcher can select and activate the result. The old reference's host path can be stale after relocation; matching bytes in the sealed store does not repair that path. No marker, active profile or production route is changed.

Apply the patch on Modules tree `bdd4b225a6be2bcf11091f120a7fd1c9106623bc`, and run the exact tests in [the native receipt](checks/native-check.json) with the coordinated dependency lock.

Verified result tree: `a319a2cfabc0eb27694f2bfd1ba82f1d5fcf98af`. Both new cases exercise JSONL and SQLite donors. The typed model fixture records one completed request with 120 input and 30 output tokens and compares the nonempty context observation. The attachment fixture uses a stock stored PNG and compares the image reference and content hash without using the old physical path.
