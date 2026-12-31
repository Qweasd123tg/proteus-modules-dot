# Pending native Desktop gate, exact tests and one-build command

No native test run for this candidate; isolated fixture executable is not the Desktop test binary. Current clean candidate based on c7b0e3d525535edc74eb17daf7a584e51366251c and picker blob4a0d7313009227b35c34402819fcd074e81a7fc4→0ee97f643db9c76d508ec994576fac849a22c3e5. Patch SHA b478a8960cc5ebcc0749c9ddd29ca8032f5910d1272ae118a7d53b8009d54af8. Older local640c cannot receive this patch directly; latest upstream may advance, re-fetch/check exact current blob and no overlapping accepted patch prior to applying. Use separate permitted checkout or coordinator-owned exact isolated test transaction, no app-branch push. Validate `git apply --check`, exact postimage, `git apply --reverse --check`, restore candidate after testing as required. Do not change pins/lock/vendor; native preflight requires approved storage recovery, workspace>=800MiB and sufficient memory plus exclusive CPU7 grant. Measured repeat workspace552.75MiB, below guard. Do NOT start while below guard or delete artifacts to force it.

With repository-pinned Rust1.100.1 and prepared offline Cargo cache/target/sysroot selected, one standard serial package test build:

```sh
export CARGO_BUILD_JOBS=1
export CARGO_INCREMENTAL=0
taskset -c 7 cargo test -vv --locked --offline --no-default-features -p proteus-native --bin proteus-native --no-run
```

This is the same package, no-default-features, locked/offline, serial/CPU7 policy used in accepted native verification; `--no-run` makes one test ELF available for all filters. Use the actual fresh Executable path emitted by this build, verify it is newly linked and hash it. Do not reuse an old executable if the build fails or relink separately for each filter. Run the following filters on that same ELF (the value NATIVE_TEST_ELF is the emitted verified path, not the isolated picker fixture):

```sh
taskset -c 7 "$NATIVE_TEST_ELF" ui::settings::providers::picker --test-threads=1 --nocapture
taskset -c 7 "$NATIVE_TEST_ELF" ui::chat::mobile::options::tests --test-threads=1 --nocapture
taskset -c 7 "$NATIVE_TEST_ELF" ui::chat::mobile::picker::phone_reads_live_desktop_policy_only_from_the_addressed_window --exact --test-threads=1 --nocapture
taskset -c 7 "$NATIVE_TEST_ELF" ui::settings::models::choices::tests::suggestions_are_local_to_the_connection_and_do_not_revive_hidden_presets --exact --test-threads=1 --nocapture
```

Expected 11 current-source registrations (4+5+1+1; check actual fresh --list):
- ui::settings::providers::picker::cached_version_keys_keep_family_order_and_stable_numeric_ties
- ui::settings::providers::picker::tests::numeric_versions_keep_overrides_and_compare_minor_components
- ui::settings::providers::picker::tests::explicit_order_coverage_preserves_versions_ties_and_hidden_payloads (new native product test)
- ui::settings::providers::picker::tests::picker_round_trip_scopes_repeated_names_and_appends_new_models
- ui::chat::mobile::options::tests::only_offered_model_and_effort_choices_leave_desktop
- ui::chat::mobile::options::tests::grouped_routes_replace_the_model_select_and_keep_effort
- ui::chat::mobile::options::tests::catalog_without_select_disambiguates_visible_providers_and_bounds_ids
- ui::chat::mobile::options::tests::hidden_even_if_active_or_last_route_and_never_revived_by_legacy_select
- ui::chat::mobile::options::tests::same_labels_order_and_efforts_as_desktop_including_stale_clicks
- ui::chat::mobile::picker::phone_reads_live_desktop_policy_only_from_the_addressed_window
- ui::settings::models::choices::tests::suggestions_are_local_to_the_connection_and_do_not_revive_hidden_presets

These cover exact typed sorter, actual hidden model/effort owner and settings roundtrip, paired phone menu/catalog revision and stale index coupling, per-window scope, actual provider producer and stable Unicode/version/duplicate/stale order. No native pass claim until real tests run. Visual/user-facing actual stress still not measured (provider editor native interaction and paired phone route), no renderer/FPS/whole-process claim. Any missing registration or failure is a blocker, not permission to silently narrow tests.
