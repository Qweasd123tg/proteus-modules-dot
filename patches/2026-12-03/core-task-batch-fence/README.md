# Keep task calls in the role-based scheduler

Core base: `58ccd1f3a261ae2a01167a0a4b6d0ac8cf2052a9`.
Result tree: `2aabfacfd080a7a054e318709de52d07751dd0a2`.

Apply in Core with `git am /path/to/core.patch`. A clean apply reproduced the result tree.

The ordinary parallel-group predicate now rejects `task`; the existing task-only branch is the sole owner of role eligibility. Previously a prior ordinary parallel call could absorb a task whose registered specification advertised generic parallelism. The built-in spec does not advertise that flag; this protects the scheduling invariant if a spec differs. Do not change tool visibility, per-call authorization, the role rules or cancellation.

The native regression uses local in-memory read-only probes which only record their name and yield. On the unmodified runtime all six test calls started together. With the patch the ordinary groups still overlap internally, tasks without eligible roles run in order between those groups, all six policy evaluations still occur and result order stays the same. No real tool or model was invoked in this regression. Exact Core library suite: 788 passed, 4 ignored. No packaging or app performance benchmark.
