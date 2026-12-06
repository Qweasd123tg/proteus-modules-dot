# PR11o: private selected process authority and first-generation pin

## What exists and what this patch proves

The feature-only Core constructor now separates an independently pinned
effective profile/absolute workspace/session check from adoption of the
**concrete** already admitted ProcessMigratedTextStore. It does not accept a
generic dyn MigratedTextSeedStore as authority, has no default route, and
checks the original verified seed with the existing plain-message predicate
before returning a one-shot internal MigratedTextSelection. The immutable
profile check can and should run before any private worker is started.
A profile SHA or slot ID alone does not authorize a worker/root.

Source base: exact PR11n native Core tree (local source receipt). Existing
PR11n matched-process test still proves the explicitly pinned isolated
fixture, not an arbitrary installed runtime. The new checked handoff is
source-only here; two pure tests are supplied and were not run.

## Exact existing startup seams

- Core process_adapters/config/private_conversation_fixture.rs
  start_private_conversation_fixture_with_observer creates a fresh immutable
  ProcessComponentBinding for one private unary authority, checks fixture
  root and pinned ELF, sets the filesystem cwd and reserved launch mode
  only after normal config checks. Its external test runner provides the
  immutable read-only executable mount.
- process_adapters/config.rs ProcessComponentLauncher::start_broker currently
  has a cfg(test) private_conversation_fixture bool. Do **not** just expose
  that bool, or add a serialized AppConfig key to set it.
- ProcessExportClient::pin_initial_fixture_worker calls broker.snapshot
  (observation only), rejects unless generation 1, PID present and no
  last_failure, then creates a nonforgeable BoundProcessGeneration. It neither
  starts nor waits for another actor. Existing start_worker_generation()
  uses ensure_initialized_generation and may start a fresh worker; do not
  use it for pinning an admitted storage slot.
- ProcessExportClient's bound invoke and
  ComponentBroker::start_invocation_for_generation keep a lost peer lost,
  including negative/uncertain writer status. SelectedConversationClient
  checks its exact immutable admitted binding/Launch again, not a new
  manifest that could reconnect. Process/transport generation is different
  from the SQLite physical incarnation.

## Narrow working route once the external launch authority exists

1. The explicit trusted caller verifies activated source retirement,
   independently pinned expected destination head and canonical seed,
   quiescent/no pending state through actual worker bootstrap, approved
   packaged worker and sandbox/root. Use existing independently verified
   profile pin via VerifiedProcessTextProfile::verify before any worker,
   not a hash generated solely from current runtime inputs.
2. Mint a private non-cloneable launch permission from that authority,
   carrying the exact approved package/immutable executable, private
   process cwd and constrained mount, and exact Launch. No serialized mode,
   arbitrary path, command, arguments, mount, environment or permission
   supplied in an HTTP request or profile. Keep even inactive legacy
   session-storage component declarations out of this narrow profile.
3. Use a dedicated private helper in process_adapters, narrowly constructing
   the existing v3 ProcessSpec and immutable one-export binding with fixed
   authority/role/mode/default frame budget. Do not use arbitrary catalog
   registration or a generic dynamic method router. More direct is one
   ComponentBroker::connect in that helper with the already verified launch
   spec; the helper can construct a private fresh-only client from exactly
   the admitted single export, avoiding an opt-in switch on a generic
   catalog launcher. CONNECT performs one handshake and starts the selected
   worker once; no other startup action or user dispatch is implicit.
4. Pin only that freshly handshook broker exactly once with the existing
   generation-1/no failure/PID snapshot logic, constrained to the resulting
   fresh private launch type. Never accept a raw numeric generation or pin
   an arbitrary reused ProcessExportClient. If cancellation or death
   happens before pin, drop the only owned broker and fail without fallback.
   After pin the selected typed client never restarts or silently retries,
   and status remains tied to exact original operation and body.
5. Build ProcessMigratedTextStore from that admitted client and reviewed
   birth/seed, then consume the verified profile and port using
   MigratedTextSelection::from_verified_process. Startup may accept that
   opaque selection through an explicit non-default private entry. Do not
   introduce discovery, a second worker, public route/CLI, or legacy
   fallback in this lifecycle.

## Remaining blocker and checks

Reading an ELF at an absolute canonical path and comparing SHA-256 does
not prove the executable started from the same immutable file: startup
will subsequently open the path again. The native test fixes this with an
external read-only pinned mount. For non-test authority a trusted deployment
must supply an immutable executable/package plus exact scoped mount or a
constructible pinned handle from the process host. Release metadata alone
is not that capability. This patch deliberately does not widen the fixture
bool or create a production launcher without the missing authority.

For the next exact paired executable witness, verify zero child creation
on wrong profile/origin/package/mount, mismatch/unknown head/no fallback
under actual writer lease, only the exact original peer after handshake and
after worker death, no arbitrary configured env accepted, status remains
unanswered instead of a restarted write, no legacy actor in selected mode,
stock default unchanged. No new process/permission surface is implied.
