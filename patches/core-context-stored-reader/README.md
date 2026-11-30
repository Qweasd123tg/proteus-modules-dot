# Core: one stored-session context-map reader

Base: `Proteus-harness/Proteus-core@550603155239238fdf73777d53d77f327d1e7a71`.

## Remove: duplicate stored-session orchestration

Previously:
- HTTP `GET /context` for a stored session → open store → verified summary if present → otherwise build/load the full read model → compose context map.
- Public `AppServerHandle::context_map_snapshot_for_session_dir` → open store → always build/load the full read model → summarize its history → compose context map.

Now both call the private context-map reader. The existing verified summary path supplies counts without decoding conversation or transcript rows. On a cache miss both still use the original validated read model. The public handle no longer requires the unrelated full cached representation when a current summary already exists.

## Keep: boundaries and sources of truth

HTTP session resolution, routing to a live instance when present, and authentication are untouched. The public handle still canonicalizes the supplied directory and provides its own config and activity. The inactive read opens no agent runtime or writer lease. Session Storage still owns validation and the cache source stamp; journal, cache format, telemetry, task error context, SDK and response schema are unchanged.

## Verify

Apply the single component patch with `git apply --check --whitespace=error proteus-core.patch` from the base checkout. The regression test reads a synthetic inactive session first via authenticated HTTP, then through the public handle against the fresh summary. It compares the whole JSON response, checks that activity comes from the caller, checks that the underlying journal bytes do not change, and checks that the dormant session was not launched. This is not a Desktop performance claim.
