# W275 Desktop: render generic approval arguments without cloning an unfiltered object
Desktop 3ece093f8c7988ba462f676e0d67e3c3802539f2. Dot 1cb79171f30238149723dd026884fc0c378fca13.

The generic approval card used to deep-clone the whole JSON argument map, remove “justification”, then pretty-print the rest. If there is nothing to remove, print the original map by reference. If justification is the only field, return the same empty body immediately. For mixed objects retain the original implementation: e.g. preserve_order may swap the last field into the removed field's position. Preview → full text/copy receives precisely the same bytes and same borrowing/ownership. No change to permission decisions, request identity, prompt scope, server preview selection, patch/subject handling or full action data.

Benchmark: real typed AppApprovalRequest/ToolCall, exact approval_body and tool_display sources, isolated native Rust process. Additional requested Rust heap, not PSS or whole UI:
* 12 MiB UTF-8 argument inside a displayed nested array, no justification, sorted serde_json: **37,749,451 → 25,165,868 B** peak while producing identical 12,582,941-byte full text (preserve_order: 37,749,223 → 25,165,868 B).
* A 12 MiB justification as sole argument: sorted **12,583,557 → 10 B**; both returned no fallback body. This measures approval_body only, not the separate reason label.
* Mixed argument maps, 10,000 scalar fields + justification, borrowed 12 MiB patch, normal shell subject and server-supplied preview retained previous outputs and peak allocation behavior. Final full text remains intentionally available for inspection and copy.
* 6,144 source selection/byte/borrow-tag comparisons across six tools per map mode (12,288 total), plus eight dedicated scenarios per mode. Included native regression tests for order, filtering, empty and nonempty cases. Rustfmt and strict git apply passed. No full Desktop build, GUI or FPS measurements.

A more generic key-only mirror avoided even mixed clones but roughly doubled sorted-map formatting time on a synthetic 10,000-key flat object and increased total allocation requests. Discarded rather than trading resources in another common code path. Machine/time variance is not evidence of a speedup. Details in rejected-key-mirror.txt; accepted case results in validation.txt (verify.py, fixture.rs).

Patch SHA-256: c8f6bd43bd988b4ebe6eb506706f9569d766549cd9be971fc74a549b690a2465.
