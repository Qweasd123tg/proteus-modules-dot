# P4 / E2d67: acceptance for an installed continuation

This is an acceptance gate, not installation authority or a transfer
implementation. Use only a new isolated test home, a pinned build with
fixture features absent on the **measured** Core and storage worker, and a
pre-existing independent authorization derived through the product's
approved path. The driver must not synthesize authorization from a path,
UUID, observed proof, receipt, profile, environment variable or JSON file.
Use the same exact configured descriptor and sandbox throughout; no
fallback launch, changed grants or real model traffic.

## Required outcome, for each donor backend

1. Seed a JSONL or SQLite donor with distinguishable text; explicitly
   prepare confirmed V3 custody using the separate pinned synthetic setup
   and stop/reap every seed process. Seed an **ordinary** sibling in the
   same workspace with different UUID and text; capture its metadata,
   journal and Control independently. Capture the original donor files,
   installed publication record, catalog, and the selected receiver's
   quiescent head, exact prefix, facts and literal bodies through a
   read-only SQLite snapshot. The receiver of both donors is SQLite.
2. Start the actual explicit installed `--continue-confirmed-text`
   command with the original canonical saved alias, full UUID, loopback
   HTTP and a random bearer token. Require the exact mapped Core and
   worker, and authenticated `/conversation` and `/history` with the
   whole transcript. The narrow writer listener does not expose
   `/bootstrap`, `/resume` or the ordinary session catalog. An otherwise
   valid `POST /send` with an invalid bearer must return 401 and leave
   the independent durable receiver, donor and sibling unchanged. Send one
   distinguishable text request through the normal protected app route
   with the **local reference model**. Require the expected two new rows
   with the original prefix byte-for-byte identical in the HTTP shape.
   Independently corroborate the confirmed Control receipt and exact
   receiver head, appending precisely one terminal and one open record,
   with old facts untouched. An HTTP acknowledgement alone is not proof.
3. Stop the settled selected Core and verify both it and the actual
   worker exit. The current writer listener does not expose a graceful
   shutdown route, so this is a process-reaped check. Start a new
   nonfixture Core with the same installed selection and no reconversion,
   fixture flags or borrowed process-admission state. Repeat the invalid
   bearer check, and verify the same saved UUID, prefix, new turn and
   durable terminal/count. Do not send a second authorized turn.
   A read with the E2d66 explicit read-only command
   does not prove restartable writer admission; record it separately if
   a new writer is not implemented yet.
4. Try the existing migrated alias paired with a wrong UUID (prefer
   the real ordinary sibling UUID) and the sibling alias paired with
   the migrated UUID. The explicit continuation must fail before ready,
   preserve both states, and never fall back into either ordinary chat.
   Also reject a nil UUID and an explicit pre-positional continuation
   flag used with non-HTTP `server stdio`, with the exact CLI diagnostic.
   Do not pass or reinterpret freeform trailing prompt text.
   Require a valid control attempt on the same exact binaries; a
   general launch or sandbox failure cannot satisfy these negatives.
5. Independently recheck the donor, ordinary sibling, custody and
   catalog, and all receiver application data from the last expected
   state. Existing diagnostic lock payloads and SQLite sidecars are
   not part of the application-state invariant. Fail if a new session
   or transfer leaf appears in the read/write/restart/negative phase.

Report per backend the precise revisions, source trees and binary
digests, evidence that processes exited, and actual sandbox mode.
A direct synthetic setup under an approved test descriptor is not
the configured shipping sandbox or product installation. A successful
text turn does not certify tools, cancellation, general replay,
duplicate delivery across restarts, or Desktop.

## Stand use

Run only from the serialized native lane once the candidate build has
its real independent writer descriptor. The known seed pair creates the
disposable donor and custody data; no fixture feature or runtime pin
variables are used for the measured startup. The exact Core receipt
names the hashes `manufacturing_inputs.worker_input_sha256` and
`manufacturing_inputs.writer_descriptor_input_sha256` of the independent
build inputs. The controller does not build, modify approved manifests,
change configured sandbox options, or touch existing installations.

```sh
python3 -IB recovery/pr11e2e67-acceptance/continue-confirmed.py \
  --disposable-native-continuation \
  --core-tree "$CORE_TREE" --core-receipt "$CORE_RECEIPT" --core-archive "$CORE_ARCHIVE" \
  --worker-tree "$MODULES_TREE" --worker-receipt "$MODULES_RECEIPT" --worker-archive "$MODULES_ARCHIVE" \
  --worker-pin "$APPROVED_WORKER_PIN" --writer-descriptor "$APPROVED_WRITER_DESCRIPTOR" \
  --core-feature private-conversation --core-feature private-installed-diagnosis \
  --core-feature private-installed-worker-pin --core-feature private-pinned-installed-writer
```

The expected feature set must match the receipt exactly; if the same
binary includes the separately enabled E2d66 reader, also supply
`--core-feature private-pinned-installed-reader`. Omit archive flags
only for still-materialized, exact executable paths in the receipts.
This driver includes no fallback when the configured launch is blocked.
