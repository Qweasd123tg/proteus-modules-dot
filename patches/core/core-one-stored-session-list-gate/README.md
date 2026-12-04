# B105 Core: share the stored-session list scope and availability check

READY, readability-only. Core 5c110430ce62b1e57dc700294289ca44b0a2aef9.
Strict standalone and both orders against exact B105 queue
646b5999ead9a82517a08daf17acc88beb85d977 →
567ba07bf33bf6d628926079841234139c84a234.

The two existing public methods for static persisted session lists differed only
in the workspace to request, while independently implementing the no-config
and no-storage checks. Both now use private stored_session_summaries, the one
owner of the gate and config-store-root selection. Each still dispatches to
its original global/workspace reader. Scope, errors, request shape and order
stay the same; the live HTTP /sessions catalog, session activity, permissions,
storage behaviour and authorization are untouched. Production change: one file,
13 insertions, 15 removals. No performance claim.

./run.sh runs exact method extracts with real config-path/root logic, real core
list wrappers/catalogue mapper and inert storage implementation of the same
Contracts. 420 exact A/B result/error/ordered request bytes; no-configuration or
storage absence issues no request, validates workspace filtering, inline and
ordinary config paths, order, archived parent, preview, missing locator and
typed backend failure. This is neither live HTTP nor full Core/Portable.

Rejected separately: removing the pre-sorted fast path in startup candidate
ordering preserves exact native candidate order, but on an already sorted
50,000-row fixture allocates an extra 1,600,000 B of sort workspace without a
demonstrated latency benefit. ordering-hold.log retains the three exact-order
cases; no sorter patch submitted.

Применение: git am 0001-core-one-stored-session-list-gate.patch
База: 5c110430ce62b1e57dc700294289ca44b0a2aef9
Коммит: 7b63fdd02e0816aef11e782a0f778cde787c4cd9
Дерево: a00d8b7f3e87e14c88c468865920185d22447fbd
Компонент комплекта: core
