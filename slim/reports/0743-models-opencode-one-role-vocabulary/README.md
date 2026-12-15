# ARCH159 / Models: one OpenCode history-role vocabulary

**Candidate**: [opencode-one-role-vocabulary.patch](opencode-one-role-vocabulary.patch), SHA-256 `44b2cd73f14787c6273e496ca418db53eb23702f94a19bcdae6bb105400bd4b4`. Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860`; Dot `34f4575553ae64dc5bd52bd41a98a56494c9bfa7`. No remote writes.

The model adapter and the OpenCode compaction callback specified the same four roles independently in opposite directions. The latter created a new object literal for that lookup on each message. `components/model-runtime-js/opencode/roles.mjs` now owns one four-role vocabulary and derives the inverse at module load. The request alias **Developer → system** remains intentionally one-way: native **system → System**, not Developer. Each phase still owns surrounding validation, history encoding, and errors. The durable compaction context builder's separate strict role checks (including dropping standalone Tool rows after attaching results to calls) remain unchanged. Also unchanged: parts, content and tool authorization, provider/Go identity, cancellation/health, routing. This is not a Pi or cross-provider role unification.

**+11/−4 production JS lines (+7)**, +446 installed JS bytes each base. No CPU, latency or memory claim.

## Exact patch proof

One artifact works in both places. [122 previous Modules patches](full-stack.tsv), including #0732 alternative and #0738, were applied in the published proof order with each predicted tree exact.

| Base | Before | After | Reverse |
|---|---|---|---|
| Stock | `ad0bb0adfe25818db4d2ce3a698869889de3d700` | `477d1621c5b2e2135841bc4e927b2d05982fa6ea` | stock exact |
| Full Modules stack | `8887cb5ec14792b32f4b5f963ad42fb8141c67c6` | `f9e53ee1266b206e89c478c883e01d7464bcc02e` | full stack exact |

Private Git index: forward `--whitespace=error-all` and diff check, exact tested result, rejects reapply, exact reverse. Actual installed OpenCode JS bytes verified against those indices; Node 24.12.0, pinned OpenCode SDK 2.0.22. Installer reused the offline same-lock dependency tree (37,263 files verified by inode per prefix). No claims about package download or full portable installation.

## Proof scope

- **100 tests passed, 3 identical skips, zero failures in each of all four trees**. Model worker/projection suites 55 passing, three skipped, workflow/context suites 45 passing. The same sibling portable Core was unavailable for the three named cases: model metadata/options/validation/persisted selection, quota identity/windows/USD budget, native overflow/ack plus tool effect through cold resume. None is represented as covered by the fixtures.
- [roles-oracle.mjs](roles-oracle.mjs): **410 strict byte observations on each base**, SHA-256 `acb5c862abbee63b0f08638b1fdc0cf51ed4b394dca81b6f84fa9038e9c0d575`. Invokes the real request converter and the private SDK compaction callback converter (test loader exports it only for this process). Four roles, exact Developer alias, ordering and tool payload, Go session headers, unrecognized roles, malformed parts, cancellation before conversion, error/accessor order and independent durable compaction behavior.
- [mutate.py](mutate.py): **4/4** deliberately introduced role drift cases detected on each base (Developer/Tool/System direction and existing lookup behavior). Only isolated scratch copies mutated.
- [compact-wire.py](compact-wire.py): **33 installed-worker frames, 50,199 normalized bytes** `fc243864e4d6064ff8ac45d7c012941eb52cdb85af001a46a5dd13cb0400dc82`, **4** buffered/stream requests through fake in-memory transport, 4,110 bytes `740480721bb58d491228ea0a52a926564bd0abb66f5b096ca381c329938162d1`; same across all four trees. Callback role sequence System/System/User/Assistant/Tool/User, valid/invalid compaction and unknown role rejection, two cancellation cases, ordered tagged System and Developer updates in Go/Zen SDK outgoing requests, real local PNG read in a disposable directory and subsequent synthetic tool/context path.
- [opencode-wire.py](opencode-wire.py): **41 installed model worker frames (28 callbacks)**, 19,140 bytes `c83e71a2c5c94c5a09a0cc2a2f32af6906c17b28afce3579ea20b06592a1d6a5`; **8** mock SSE requests, 5,136 bytes `fad242304c310148a140c67a82e67b8c587283570b040b64c8985aae22efd2d5`. Go and Zen configured separately against memory fixtures, stable model/route IDs and tool bindings through history and continuation; only ephemeral paths/UUIDs normalized.
- No external socket, credentials or API, no real provider, Core, GUI, permission change, performance or RAM measurements.
