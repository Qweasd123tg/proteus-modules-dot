# P4 / PR11k. Offline authority for retiring old session storage

Read-only source assessment, exact old Modules ec17e900b686f95cd578ecad654ff9853efb49ca
(native provenance 7eb86b6e3ed5769cd0ebc4b9ac442f3c111b1ac47ff1a0cb05471d8ebc7eaf59),
Core staged PR11j host and PR11a native activator. Files independently
hashed in EXACT-SOURCE.sha256. No new worker, writes, or native run.

## Source-backed writer and maintenance map

| Old activity | Exact source | Boundary |
|---|---|---|
| Open, Create, AcquireWriter | Modules storage/session-storage/src/service/sessions.rs:22–60,193–238,263–328; service/control.rs:6–14,42–54 | Fresh Open/Create/Acquire reject strict unknown migration_activation. Old resident Writer may mint another token without reading Control, but holds the same physical lease throughout; activator must refuse. |
| Commit, metadata, blob put, delete recovery | Modules service.rs:182–188,290–323,357–378; service/commits.rs; service/objects.rs:65–79,83–114,164–226 | Normal writes are token/lease guarded. Pending deletion recovery can acquire the stable lock again, then rechecks the ledger under ownership. Unfinished deletion is an offline stop/reconcile condition. |
| Last ReleaseWriter | Modules service.rs:166–180,330–354; Core core/session_store/remote/writer.rs:240–249,512–525 | Acknowledged Release may mean one token; Hibernate keeps ownership. Last close drops backend under old lock, SQLite may checkpoint, catalog close can still publish. Core Drop ignores release transport error. |
| Standalone --compact-archive | Modules components/session-storage-module/src/main.rs:126–150; storage/session-storage/src/archive.rs:85–93,121–156; blob_codec.rs:155–198 | Takes same lease but does not open Control before packing and replacing blobs. Pack can already write shared chunks. Only final prime_catalog opens retired control and can return error **after mutation**. Journal hash/logical payload can stay unchanged while physical source changes. |
| Display cache / reindex | Modules service/cache.rs:85–155,175–198; service/catalog.rs:323–435; service/catalog/durable.rs:370–414; Core core/session_store/remote/view/cache.rs:146–161 | WriteCache uses locator+prefix+process-local mutex, not stable file lock. Final recheck is only session.json identity. Detached catalog replay reopens/revalidates before save, but save checks journal/WAL/blob stamps, not Control or physical slot lease. Old pre-admitted cache/index jobs can run past new source flock or marker after their checks. A fresh old opener is refused, not a drain proof. |
| Cold OpenSnapshot / catalog | Modules service/views.rs:70–115; service/sessions.rs:78–90,165–188; service/catalog.rs:342–343; backend/sqlite.rs:18–27,43–55; record-store/src/sqlite_rows.rs:101–109 | Cold OpenSnapshot may publish derived catalog sidecar without a writer; normal List may rebuild sidecars. Audit omits durable sidecar emission but still opens candidates; a retired marker can yield an error. SQLite OPEN_READ_ONLY + BEGIN DEFERRED is neither immutable archive mode nor proof that WAL/SHM names/bytes are untouched on a writable root. |

## Shutdown is not an archive freeze

Core app_server/control_plane.rs:69–80 cancels profile watch and awaits
per-handle close. app_server/runs.rs:434–461 waits tracked settlements
and admission, not unrelated old handles/catalog tasks. HTTP
app_server/http/commands.rs:20–23,265–269 iterates a current all_servers
snapshot before notifying listener; http.rs:137–146 spawns connections
without joining them. Legacy http/lifecycle.rs:176–255 intentionally
keeps delete alive if HTTP waiter disappears. A later session activation,
a separate old process, and not-yet-joined background tasks are not
fenced by the one HTTP ACK, event, idle heuristic, or old lock alone.

Native PR11a previously tested old JSONL and SQLite multi-token close +
legacy Open/Create/Acquire refusals after the marker, on separate
synthetic fixtures (receipt eec0956207ef56643b954a7f0a5265de47df95f420001a95762db32ba02d363b).
PR11j proves same new selected carrier through two confirmed turns; it
does not prove old shutdown or maintenance behavior.

## Narrow viable offline fence

1. Explicit operator-selected canonical old root/slot/UUID with one
   controlled ownership domain. Disable new old work/autorestart on this
   archive and await all affected Core/server/stdio/ACP/workers and
   cache/index/maintenance processes. Require old writable aliases and
   pre-existing write descriptors absent. A single RO bind is not
   revocation of another writable alias or an already-open FD.
2. Acquire exact stable old sibling lease after drain. Never unlink lock
   inode. Stop on pending delete/unsettled effect, foreign generation/
   session, or dirty SQLite WAL. Wait SQLite last close/checkpoint and
   reader exit before physical raw capture. Decode via old stock reader
   on a verified closed **scratch copy**, not directly on sealed archive
   (the read API can derive caches or companions). Record physical files
   separately from logical revision and typed prefix. Include derived
   files in the byte seal or explicitly exclude them by policy.
3. Prepare destination outside legacy config/sessions enumeration:
   a dot-prefix alone is not hidden (sessions.rs:100–137). No symlink,
   hardlink, or shared writable alias old→new. Verify identities/hashes
   and prospective destination seal; independently pin fresh scope/log/
   generation. Distinguish immutable staged digest from mutable carrier.
4. Activator under exact old lease rechecks pinned source + stage,
   atomically installs typed old sibling marker and fsyncs its parent
   (activate_fixture.rs:170–218). While the source is protected, controller
   has at most a narrowly scoped metadata write route. Old data, control,
   and stable parent ownership inode thereafter inaccessible for old writes
   (read-only in every old namespace, or unmounted). If marker published but
   ACK lost, reconcile exact marker + fsync; do not re-install mutable
   legacy control or silently reopen it. Privileged OS actor outside
   controlled domain is not claimed to be fenced.
5. Select activated target before stock storage/catalog. New writer alone
   may open selected destination after verifying head and owning its own
   lease. Missing/stale/busy/unconfirmed destination after marker means
   unavailable, no old reopen or default chat. A GET/SSE is never an init
   authority. Unresolved task-restart or multi-root authority contract is
   the remaining product blocker, not wiring /events or ordinary startup
   optional arguments.

## Negative matrix for disposable synthetic data (not run here)

- Source locked with old two tokens / after first Release / Hibernate:
  activation refuses, no mutation; after last confirmed exit/close and
  lock takeover, exact capture can proceed. Native multilease witness is
  reusable, but not a replacement for production process drain.
- Marker + exact old worker: Open/Create/Acquire/unfinished-delete
  recovery refuse before writes; separate clean original-control copy is
  a baseline only. Physical journal/metadata/blob names and digests match.
- Separate marked writable synthetic JSONL with packable payload:
  old --compact-archive can mutate blobs/chunks before a final rejection;
  compare raw files independent of command exit status. Re-run those old
  maintenance entrypoints in completely RO/absent source/control
  namespace; assert no raw file changes and no new sidecar/control alias.
- Already admitted cache/catalog writer before snapshot publication
  (fixtures only): same source flock isn't sufficient. Actual offline
  gate must wait or deny old writes. Compare sidecar names/hashes and
  temporary remnants, not just logical history revision.
- Stale source/UUID/slot, alias or replaced lock inode, unfinished delete,
  nonempty SQLite WAL, foreign receipt, missing or busy new target:
  refuse ahead of any legacy fallback/product route. Preserve archive bytes
  and surface exact unavailable condition instead of inventing recovery.
