# Desktop: hand the timeline index request to its worker and back

Desktop `97b0cf76ef8d664cb888bf399030db1a493a71ac`, dedup Dot `b1c71707169a147421101ce109b7c6869e52e1c5`. One new product patch, unrelated to the #0735 stack correction. Applies cleanly to the base and after #0676, the existing ready patch touching the timeline file.

The navigation gutter loads a turn index for a particular session and revision. Previously the owning request waited in the UI task while two extra buffers (session path and revision string) were copied solely for the fetch. The background task now owns that request and returns it together with the result. The separately retained identity in Loading is intentional and unchanged; completion, stale-request checks, retry logic and HTTP contract are unchanged. No new persistent state or cross-component API.

- Exact old/new `Timeline::request_index` method bodies type-checked against genuine cached GPUI task/entity/context types, with stubbed application methods. No GPUI window was run.
- Exact worker transfer on a real secondary OS thread, with a synthetic observing API: 16 success/error, short/long revision and UTF-8/non-UTF-8 path cases (8 per implementation). Result and returned request matched; original worker received two newly allocated buffers; patched worker and completion received the original path/revision backing addresses. Ownership observation, not an app RSS or latency measurement.
- Real pinned Desktop API against a local HTTP stub on 127.0.0.1 with synthetic data, six requests. Old/new produced the same `GET /history/turns` request line, percent-encoded session path + revision, decoded success index, 409 stale response and invalid JSON error. No external provider, production Core, workspace build or FPS benchmark.
- `git apply --cached --check --whitespace=error` passed independently standalone and after #0676. New patch SHA-256: `d308650018aa81fd6daa596647b91f2167ee47551512c704a912b0fd6f13182f`.
