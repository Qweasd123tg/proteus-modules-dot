# P7: a late ACP cancel does not overwrite a settled success

The existing ACP prompt keeps its cancellation token while ordered terminal events drain. The old success check would discard the successful payload if a cancel arrived in that tail. Give the already-settled result priority; unchanged typed cancellation, timeout, error mapping, notification order and fallback sending.

The deterministic mapping unit test fails on the extracted old behavior (successful output discarded), then passes on the patched path (full original payload). With matching Core, the entire native `acp_server` suite is **11/11**, including real cancel and timeout distinctions. These are separate results; the overlap itself is pinned by the deterministic mapping test, not a timed race assertion. No protocol fields or external real model.
