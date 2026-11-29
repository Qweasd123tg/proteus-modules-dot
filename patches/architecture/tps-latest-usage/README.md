# TPS: request only the latest eligible model sample

TPS used to transfer a session's entire usage report to display a single
completed direct request. `/usage/latest` applies the existing session
admission and projects zero or one row before HTTP serialization, with the
old latest-finish/last-tie semantics and optional selected provider/model.
Display logic, unknown vs zero output, and the full Usage page are unchanged.

The extension falls back to `/usage` only on the specific unknown-endpoint
404 from a retained Core. Errors such as a missing session stay errors.
This does not change the internal storage read or storage protocol.

Apply the patches in their respective checkouts:
- `core-tps-latest.patch`: Core `550603155239238fdf73777d53d77f327d1e7a71`.
- `ext-tps-latest.patch`: Extensions `0377b7155cca744f9fbf8d0a32c4eae175359140`.

Native Core and built TPS tests use synthetic local data. No live model,
Desktop latency, or memory benchmark.
