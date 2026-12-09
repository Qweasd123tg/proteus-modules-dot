# Wave84: what owns «empty» in Desktop settings

Desktop f4c129e9fefeb143a3ff568445f532fd6d0ec19b; Dot d16c575ca49d64cb4c3edea310bfa13989d10496. Exact-source review only. No code change, update/download, persistence or native execution.

## Same meaning: Git catalog source availability

- `src/ui/settings/catalog/mod.rs` owns the two independent facts: `State::loaded: Vec<(Source, Catalog)>` and `State::loading`. Match using the full `Source`, not its URL/title. Presence of a matching Catalog with no entries is different from no matching Catalog.
- `catalog/actions.rs::refresh_catalogs` / its completion put entries into `loaded` after a successful read, keep a previous entry on failure, and aggregate failures into a general message. An absent entry is **unavailable/not yet loaded**, not a per-source proof of failure. A cached entry also does not prove the last refresh succeeded.
- `catalog/sources.rs::sources` uses exactly these facts: pending supersedes the per-row count; otherwise cached shows its declared count, absent shows “не загружен”.
- `catalog/view.rs::catalog_page` after the published W83 candidate uses the same cache presence, but applies it only to sources eligible for the selected scope. `catalog/overview.rs::overview_sources` deliberately enumerates cached sources only; its per-source cards are not an acquisition status.
- If these callers need another change, the safe common owner is one private borrowed `State::loaded_catalog(&Source) -> Option<&Catalog>` (or a private two-field view if both callers also need `refreshing`). Reuse it in the Sources rows and the empty-list coverage check. Do not add a general Empty/Loading/Failed enum: `cached + refreshing` is valid and requires both facts, and there is no per-source failed bit.

| Cached for source | Refresh in flight | What can be stated |
| --- | --- | --- |
| No | No | No result available. No claim about contents or why unavailable. |
| No | Yes | Waiting for its first result. |
| Yes | No | Last known contents, including a legitimately empty cache. |
| Yes | Yes | Refresh pending; last-known contents can still be shown. |

## Different contracts: don't share the empty transition

- `src/ui/settings/addons.rs::addons()` is an assembly snapshot, not a set of Git source reads. It exposes a previous result while refreshing and none on failure. MCP still has the independently editable, authoritative profile entries via `settings::addons::mcp_servers`; no assembly result means package coverage is unknown, not local edits unavailable. W81 handles that case.
- `Skills` and the extension instruction card **do** share the same provider catalog completeness rule. #0158 already places it in `settings::addons::skill_catalogs_reported` for exactly those two consumers: at least one provider, every provider supplied a catalog and no error. It cannot be reused to classify MCP or Git.
- `Extensions` local package discovery lists valid installed packages and separate manifest problems; package discovery failure is not “catalog fetch missing” and need not change install/enable controls.

## Distinct residual edge, no patch in this pass

The existing page-level loading banner uses global `!loading.is_empty()` before the W83 source-scoped empty branch. A user can select source A from the overview while it contains entries, then successfully refresh A to an empty catalog while an unrelated source B is still fetching and no other items remain. A is now confirmed empty, but the selected A view displays “Скачиваю каталоги…” until B resolves. The source dialog correctly shows A=0 and B=pending. If this is addressed, use the same source scope for the no-results pending predicate and coverage predicate; preserve last-known cache, do not infer a failure from the global message, and run a two-source A-empty/B-pending focused fixture. It is a follow-up to W83's view file, not grounds for a new cross-list abstraction.

Decision: **no-cut** in this pass. Existing call sites justify a narrow borrow helper if the scoped loading case is tackled; there is no common status worth imposing on All Catalogs, MCP, Skills and Extensions.
