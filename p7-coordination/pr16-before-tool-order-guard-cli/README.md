# P7 / PR16: active BeforeTool preserves helper order in native processes

The argument-sensitive batching guard from the **PR16 before-tool order guard** packet was tested with the actual command-line host, not its Rust unit-test executable. When a BeforeTool hook is subscribed, task groups whose parallel eligibility depends on arguments run in request order. Without the hook, eligible helpers still overlap. A subscribed hook which returns no change still counts as active.

| Fixed two-request batch | Baseline | Candidate | Effective roles (amber / blue) |
|---|---|---|---|
| BeforeTool changes amber's role | Both live together | First finishes before second starts | beta / alpha |
| BeforeTool leaves both unchanged | Both live together | First finishes before second starts | alpha / alpha |
| No BeforeTool hook | Both live together | Both live together | alpha / alpha |

Two independent runs per variant, three cases per run: **12 host process runs** (6 baseline, 6 candidate), with two helper launches in each case. The baseline controls establish that this workload really used the parallel path without the guard. Serialization is an intentional tradeoff for argument-sensitive groups with active hooks. No performance, Desktop, HTTP, upgrade, cancellation or crash-recovery claim.

## What was observed

The parent Workflow/v23 emits a single batch of two allowed calls, using an explicit fixed local policy, actual JSONL storage and two identical benign role profiles; a real Node component handles BeforeTool when enabled. Two fresh native CLI children run a fixed leaf workflow that returns a label, with no model invocation or external network. The observer, hook and leaves append small complete records to the same local journal:

* Active hook + candidate: `hook:amber, start:amber, release, leave:amber, hook:blue, start:blue, leave:blue`. The observer releases immediately when the first leaf enters; it never waits for the second on this path.
* In all overlap controls *both* leaf workflows must enter before the observer releases either. Parallel executions may record different orders; their before/after relation to release, not their timestamps, matters.
* Independently the parent journal must contain `Started, Finished, Started, Finished` with matched child IDs when serialized, or `Started, Started, Finished, Finished` when overlapping. Both statuses are completed. Role from hook/decision is matched to the actually launched profile via process ID. Returned call IDs match the two distinct original IDs in order, with outputs `done amber`, `done blue`.

The observation concerns task execution, not a prohibition on all OS processes existing at the same time. The test roles are equally permitted and differ only in name.

## Build lineage

`build-receipt.json` records the assembled base, ordered patch/tree chain, exact ordinary Core library + CLI link and compiler version. Both variants derive from upstream Core commit `b657bfd7cbf9f11ad3853893392ffa1afe95f492`; the baseline already includes seven architecture-branch patches and **is not bare upstream main**. Tree IDs are Git tree hashes, not remote commits. The candidate adds the exact PR16 guard patch (SHA-256 `767f0fb9e87b640b68115e6db5663c3bfc5ef105aa6875c3bb2d038973699a60`). In the ordinary binary its unit-test code is not executed.

| Variant | Assembled source tree | Tested CLI SHA-256 |
|---|---|---|
| baseline | `e670a2191d609b67217d59d967c0edbce3f9876c` | `f9a77af47db05e20242a4152e14b7aaadf77ad4daec6625fc18fc3512bae3d49` |
| candidate | `12e8809fd78fb548faf5c722d5f9ffb180fad9f5` | `c1f73e06c5b4dc2afc3145eadd2115cf72e5e5ea00f1a8abe48446f21df5a7fc` |

## Repeat locally on Linux

Check out/assemble the recorded variant; provide its normal CLI binary, one reference module and one JSONL session-storage module compatible with the recorded protocol. The source checkout only supplies four separately hashed example worker-SDK files. The Python fixtures and JS entry are included here; no user profiles, credentials or network required. Use Python 3.11+ with assertions enabled, Node on PATH, and an empty writable scratch directory. The helper launcher uses `/usr/bin/python3`. The observer starts only with more than 2 GiB free on scratch and the system temporary volume.

```bash
sha256sum -c SHA256SUMS
python3 -B verify.py --variant candidate \
  --cli "$CORE_CLI" --cli-sha "$(sha256sum "$CORE_CLI" | cut -d' ' -f1)" \
  --core "$CORE_CHECKOUT" --reference "$REFERENCE_MODULE" --storage "$JSONL_MODULE" \
  --scratch "$EMPTY_SCRATCH"
```

Repeat with the baseline executable and `--variant baseline`. Each command exercises all three modes. Verify the actual built tree independently (the mode label selects expected behavior, not the binary). SHA-256 defaults pin reference/storage/Node to our runs. For separately built compatible fixtures explicitly pass `--reference-sha`, `--storage-sha` and/or `--node-sha`; the resulting JSON records those identities and is a new reproduction, not the same binary comparison. Four normalized run files record the original A/B results.
