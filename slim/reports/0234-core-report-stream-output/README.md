# 0234 — Report stream does not retain duplicate rows when reopened

Core `f39b64d1ba4894127571ffea32c156d0037a9b8b`, SHA-256 `c98fb4b4c942207aa85c044b1df072075de87ff0c75e38249907d02424a551e7`. New output still collects rows for the file it writes. An already verified report only keeps its count and digest while returning rows, not a second vector of them. Output state and completion share one owner. Unchanged report format, order, queue limits, checks, and publication boundaries. Standalone reports are unrelated to Workflow Replay. Product +37/−46.

Three native runs on both sides: 10/10 scoped tests (eight stock, two differential), 274 observations per run and 20,762 identical trace bytes. Actual FIFO, file and serialization code used with synthetic input producers. The 64-row repeated report took 0 consumer row copies instead of 64; ReportStream 216 to 192 bytes, next() future 216 unchanged on this build. No full Core/HTTP test or app memory claim.
