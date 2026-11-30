# Core: compare scoped model selection with its published profile snapshot

Base: Proteus-harness/Proteus-core at `550603155239238fdf73777d53d77f327d1e7a71`.

Exact model selection, provider-picker fallback and restoration already capture the published `Arc<AppConfig>`. Admission previously converted both copies of the entire profile to JSON even when they were the same allocation. The published snapshot now confirms that common case directly. If the current profile has been republished, the original structural comparison still accepts identical contents and rejects stale settings.

This removes both conversions from the unchanged-profile path, not the stale-profile check. Lock ordering, model binding, catalogue/permission behaviour, durable metadata, reload ownership and public/IPC contracts are unchanged. The change is scoped to explicit model configuration; no end-to-end performance claim.

Apply with `git apply --check core-profile-snapshot.patch` and then `git apply core-profile-snapshot.patch` from the Core checkout. No change to the Dot repository application code or upstream refs.

The native regression exercises both a separately allocated, equivalent profile and one with changed permissions: the former admits the model transition; the latter leaves the live model, registry epoch and exact durable metadata unchanged.
