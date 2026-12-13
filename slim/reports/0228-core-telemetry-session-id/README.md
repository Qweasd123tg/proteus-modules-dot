# 0228 — One session identity for Core context-map telemetry

Core `f39b64d1ba4894127571ffea32c156d0037a9b8b`; patch SHA-256 `dc829ab2109774058748608ff32bb83937c4d697d23b38dff2a177b7f69e5756`. All production callers already supply a session UUID. Remove the private directory/no-ID alternatives and select parse/cache entries by exact log path and UUID. Keep the directory display metadata, public serialization/types and errors. Product −52, tests −1; all four stock context-map tests kept and updated.

On both sides: three runs, 7/7 scoped native tests and 384 exact comparisons per run (235,758 identical bytes including JSON/errors and access order). Includes the live, stored and usage callers with synthetic runtime/store, real temporary log files and the actual context-map/parser/cache source. No HTTP or full Core test run, no measured memory claim.
