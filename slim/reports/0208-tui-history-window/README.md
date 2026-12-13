# 0208: TUI — replace temporary transcripts with a response window

Core base `fc1ddced02f26048d2e0145048ed88f2109f5763`, verified against Dot `1281aba6240041148069ad483739492e2104e14d`. Standalone patch; −9 product lines, +5 test lines. Live state retains the actual Transcript. A root history response clones only the requested resident interval; child history moves its rows into that interval. Older pages keep the same revision/limit/request boundary checks. Neither the Core HTTP contract nor authorization changed.

30 stock tests on each side. Compared 573 A/B paired cases (558 successful and 15 expected failures), with 852 synthetic GETs per side. One separate 50,000-row export used 499 GETs per side and produced the same 12,466,783 bytes. Full evidence: [results](evidence/results.txt). That is 574 matched pairs if the export is included. Real TUI Rust source with a local test endpoint, cached dependencies, no actual Core service or Desktop.

In a *separate* instrumented test, when the root transcript was already fully resident at 50,000 rows, the last 100 rows required cloning 100 instead of 50,000. Comparing an empty slice at the end went from 50,000 to zero. For only 50 resident rows, requesting the last 100 still clones those same 50. See [12 clone-count cases](evidence/copied.txt). Counts are not latency, live app PSS or a full export speedup.
