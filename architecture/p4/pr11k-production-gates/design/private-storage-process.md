# P4/PR11k: selected Conversation using the existing Modules worker

**Decision:** use a matched, explicitly selected Core + Modules integration on
the existing component wire v3 and existing session-storage executable. Do not
add a public endpoint or teach legacy SessionStorageRequest a second journal
protocol. No startup code was changed or run in this audit.

## Verified source seams

- Exact Modules staged tree ec17e900b686f95cd578ecad654ff9853efb49ca:
  components/session-storage-module/src/main.rs::load accepts only
  session_storage/{jsonl,sqlite} with empty config. StorageExport::invoke
  deserializes SessionStorageRequest and delegates to stock StorageService.
  Keep the normal load, config, CLI flags and display negotiation unchanged.
- The stock storage/session-storage/src/service.rs maintains an old writer
  lease and fold. AcquireWriter/Commit/CommitStatus address one legacy
  JournalEntry journal. They cannot express typed Open plus owned facts
  plus one typed terminal atomically. Encoding the new journal into a cache,
  metadata, sidecar, Aggregate or ExecutionLog is not a substitute.
- Same executable already checks host-reserved PROTEUS_INTERNAL_RECORD_STORE
  before normal SDK entry under the private-record-store feature. Existing
  Aggregate and ExecutionLog modes use a shared fixed record_store::AUTHORITY
  and append_accepted/accepted with their own DTOs. Do not reuse that
  authority or either method for Conversation.
- PR11e/j linked actual storage/record-store/src/sqlite_conversation{,/attempt}.rs
  into a Core **test-only** adapter. This is not the Modules worker.
  Exact Modules workspace pins six workspace Core dependencies to git
  63f8571997f0b1525826fe1223a58b457f1d8218. That exact SDK exports run/serve
  but **not** run_unary_family. The historical exact native Modules staged
  worker was linked with Core tree 656e5d2c9fd5b7b257c8c1bfc3e455175241d364,
  not the later PR11j SDK stack. No installed package was checked here.
- Current PR11j Core includes the registered typed worker path in
  crates/proteus-module-protocol/src/unary.rs (UnaryProcessFamily/Contract),
  crates/proteus-module-sdk/src/runtime.rs::run_unary_family,
  core/module_catalog.rs::{load_with_unary_families,from_config_with_unary_families}
  and core/registry/unary_families.rs::bind_unary_family. SDK checks exactly
  one export, matching mode/version/manifest, one fixed method and no host
  features or callbacks. Core checks the full admitted authority before
  connecting. Normal ModuleCatalog::from_config still supplies an empty
  registration set.
- Existing UnaryProcessClient::call is **not** a persistent writer fence:
  it uses caller cancellation and normal broker invocation, which may wait
  for a restart. Use the established ProcessExportClient::invoke_for_generation
  / ComponentBroker::start_invocation_for_generation seam for the private
  writer client. Wire process generation and physical DB incarnation are
  different identities. SDK can return cancellation after SQL commits;
  only the exact terminal receipt/status can settle that ambiguity.

## Bounded proposed private contract (symbolic names, not an adopted ABI)

One declaration for both ends. Put exact shared DTOs in Core contracts'
internal cross-crate namespace; no addition to standard_process_authority or
legacy public request enums. Use one fixed, compiler-registered unary family,
one private method with typed request/response enum, one supported module ID,
zero callbacks/features. No dynamic choice of paths, methods or publisher
identity in configuration. This is a new *private* wire subtype and requires
an exact matched Core+Modules build, although component wire v3 and public API
remain unchanged.

**Trusted launch input:** carrier scope/log/session/incarnation; original
sealed base revision/digest; exact expected latest committed head; exact
latest terminal owner/receipt/body digest when nonempty (or sealed genesis at
seq 0); explicit ContinueExisting versus ObserveExisting if required for
recovery. Root obtained from independently approved canonical cwd / private
sandbox mount, never from a method/request path. Core verifies activation,
old retirement, package, authority and effective profile before launching
anything. User TOML cannot select arbitrary binary, mode or root.
PROTEUS_INTERNAL_RECORD_STORE is already reserved by
ProcessComponentConfig::validate_for and is not itself authentication.

**ContinueExisting bootstrap:** exactly once at admitted handshake, acquire the
actual existing SQLite stable slot lease via SqliteConversationWriter::open.
While leased validate exact schema/base seal/incarnation, latest head and
complete_attempts == head.sequence (no pending opening); when selected head
is nonempty also verify its actual final owner+original receipt/body digest.
Finding an old selected operation in a longer prefix is not enough.
No create/import/legacy fallback/catalog/batch/background writer/per-request
election. Keep one writer behind a Mutex (the SDK can dispatch concurrent
requests). Sharing this endpoint preserves the existing binary lifecycle
without merging two ownership models. A verified physical header doesn't
substitute for Core verifying and folding the independently selected seed.

| Request variant | Receipt and fail-closed condition |
| --- | --- |
| Open(owner, expected, canonical_opening) | Only fresh exact durable Open admits dispatch; Existing, mismatch and uncertain I/O never dispatch. |
| Fact(owner, fact_id, prior_count, canonical_fact) | Exact original operation+ordinal; no fact recreation if status is uncertain. |
| Finish(owner, expected, fact_count, next_history_revision, canonical_terminal) | Atomic terminal row and history boundary, same retained writer; exact owner/predecessor/current/body receipt. |
| TerminalStatus(exact_owner) | Strict selected physical read; distinguish absent, open/unconfirmed, and committed with original body; status does not write. |

For the first text-only slice, accept a bounded UTF-8 canonical-body string so
decoding transport escapes preserves source bytes. Use ≤1 MiB per body (the
default v3 frame is 8 MiB; worst JSON escaping is up to 6×). Enforce both
ends before the relevant mutation and return within frame cap; do not encode
Vec<u8> as a JSON integer array or increase default budgets. The carrier
treats canonical bytes as opaque; existing Core Turn/receipt code owns typing,
redaction and equality to the retained expected payload. Stable errors, no
unredacted diagnostics. Unsupported payload or history fails closed.

**ObserveExisting:** explicit separately authorized read-only bootstrap of
the same binary if needed after peer death (no writer lease, no authoring
or implicit replay, and no second persistent worker while the writer is
healthy). Recover the original typed terminal by exact IDs and bytes.
If in-process status is unavailable at its original broker generation,
stop admission. Do not auto-relaunch to resurrect a write under the same
operation request. Scope expands only through fresh trusted verification
after process exit. Do not combine this with pending-abandon, hibernation,
public IPC changes or live/default switching.

## Minimum matched patch and verification order

1. **Core contracts/SDK owner:** choose exact Core commit featuring the existing
   unary SDK and one shared internal DTO declaration. Keep v3 wire, standard
   capability slot list, legacy SessionStorage request/response, HTTP/desktop,
   permission schema and discovery unchanged. Do not add a generic router.
2. **Modules owner:** re-pin all six existing Core dependencies and lockfile
   together. Explicitly enable record-store object-io + sqlite-row-io features
   for the private build rather than relying on transitive feature unification.
   Add one exact reserved-mode branch in components/session-storage-module/src/main.rs
   and one adjacent typed callback-free leaf, only once the exact dependency
   pair can be checked. For product use, keep checked-open and owned-status
   physical operations in record-store (initial test used Core-local SQL),
   not a second worker or runtime. Normal load and old private modes remain.
3. **Core startup/selector owner:** compile/admit one trusted exact family and
   instantiate only after checking operator/activation, retired source, selected
   package and effective settings/mount/feature. Use the existing typed shape,
   one retained generation-pinned process client for migrated storage, and
   adapt to MigratedTextSeedStore without bringing stock storage into the
   selected runtime. Before a new dispatch, require the exact accepted
   physical predecessor and intact lease. Do not trust a warm view as authority.
4. **QA:** use exact native paired Core+Modules package (hashes and process IDs),
   not a Core-linked test adapter. Exercise both JSONL- and SQLite-origin copies,
   parent alive with the same worker/lease for two turns, no donor mount or
   fallback launch, wrong/missing marker/settings/package rejected before worker
   start, wrong body/owner/boundary/pending head and cross-process contender
   rejected without dispatch, typed manifest and wrong-method rejection,
   oversize frame and body guards, fault after actual SQL commit before RPC ACK,
   native exact status, fresh read-only recovery with no replay, unchanged
   normal/default startup and old read/write. Capture a nonempty model-context
   observation separately; current fixtures have empty usage.

## Current blocker

Do not ship even a dormant switch referring to a helper absent from the exact
Modules SDK pin; the next executable deliverable requires the coordinated
repin+shared schema+private leaf. No package/run/current production cutover was
verified in this audit. Changes to public SessionStorage/HTTP ABI, permissions,
or live/default selection are separate explicit review items.
