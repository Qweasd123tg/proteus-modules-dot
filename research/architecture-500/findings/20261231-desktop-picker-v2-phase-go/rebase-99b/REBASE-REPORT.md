# Picker V2 — upstream compatibility transfer to 99b82158

Status: phase-GO evidence on c7b0e3d5 carried forward by exact source identity; **native pending, uncounted**. No new timing, native, device, or application claim. Latest checked Desktop main `99b821585326ba74346bda8b8692c87fa73d554e`, one commit and 22 changed paths after c7b0e3d525535edc74eb17daf7a584e51366251c. Only product path of this candidate `src/ui/settings/providers/picker.rs`.

## Exact scope

Upstream picker blob changed from 4a0d7313009227b35c34402819fcd074e81a7fc4 to d00176a8cd0d7fc13f5f5bac01ce6e1d3371dcd0. The entire version sort and Picker implementation block (5635 characters) is byte-identical. Upstream moved model/provider row presentation to shared GPUI widgets and moved term matching into vendor/proteus-ui/model.rs, but did not move/change the ranking algorithm. Current `provider_model_list` still sorts before building model rows and saves full displayed order on drag; unchanged mobile options still applies `sort_by` before hidden/effort/route projection. The original complete-coverage/stale fallback proof remains. No modifications to vendor, pins, manifests, contracts, remote, IPC or filtering.

Rebased diff has the original product and test hunk content, with only the Git index header and final test hunk line coordinates changed (-409/+428 to -389/+408); stable patch-id unchanged. Isolated exact upstream snapshots and strict `git apply --check`, apply/postimage compare, reverse-check, reverse/preimage compare PASS. This is a separate new scratch fixture, not the app checkout.

- Original c7 candidate SHA256 b478a8960cc5ebcc0749c9ddd29ca8032f5910d1272ae118a7d53b8009d54af8.
- Rebased candidate SHA256 cf72bc19d56281247b7e501263ab9aa0b9c5d1f18fdaf0b5963605a29d453963; stable patch-id 383464585f44ad624f17b07204fc4362f87942ae.
- 99b before blob d00176a8cd0d7fc13f5f5bac01ce6e1d3371dcd0 (SHA256 43e311463abd0e5bec28928954140b3b7f594bdcbac9fd2db2b8f6ce631d1f73).
- After blob e021d515718e63548575d460368bf137655241a9 (SHA256 e28c40ca5ca6fa53210aaa3318a54cfef07f92dd2ea75831814ed1d7e2a05469).
- All prior FIXTURE.sha256 entries match. Re-extracted exact 99b before and after source using the same extract.py rules and compared byte-for-byte to the measured old/new fixture implementations: before SHA256 3050ddeed6ae27759d419fd9458111ad5224cee733db3bf1966ebcc6f7d83b67 and after SHA256 76ebdf0febcf88709749f0546dae1d82989512cc41c153d3ae6fb3269f774c91. Exact full current choices.rs, mobile options.rs, mobile picker policy, visual_config/mod.rs also compare with original fixture source snapshots. Pinned contracts git d897559b and Cargo.lock unchanged, so typed Offer, Desktop tuple, and actual 64KiB validator fixture inputs unchanged. No new link or timing necessary solely to prove these phase fixture bytes match; actual native main crate needs current-source fresh test link and window smoke.

Original PR3229 phase-only full 1024 rows Desktop CPU 1144.12→131.79 µs (paired .111) and Offer 1326.42→96.47 µs (paired .080); prior nearcap stale-head loss resolved by cached-rank fallback. All 48 groups, 1296 timing rows +288 focused repeats, 96 counting, actual typed parity. These are the archived c7 results; no renewed measurements under 99b. Combined ordinary controls mixed/no stable material adverse, reported without app speed claim. No source edits or measurement to old c7 fixture.

## Fresh native and verification (not executed here)

Reverify latest head and exact source before any candidate application. Use a coordinator-approved clean detached 99b source, with all four draft patches strict applied after independent peer review, or exact same composition baseline as chosen by coordinator. Retain input source and original artifacts. No app main push, no vendor/pin or lock modifications. The c7 test gate path still valid on current source. New upstream picker layout/search separation needs neighboring picker native control tests.

Prepared pinned Rust1.100.1 serial CPU7 semantic gate, default-features-disabled cached lane (not shipping-default build):
```sh
export CARGO_BUILD_JOBS=1 CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
taskset -c 7 python3 scripts/test.py -p proteus-native --bin proteus-native --no-default-features --locked --offline --jobs 1 --no-run --message-format=json-render-diagnostics
```
Use the actual fresh compiler-artifact executable, validate its new identity/dynamic dependencies and --list. Never use historical binaries if current build fails. One fresh binary for these related filters:
```sh
taskset -c 7 "$NATIVE_TEST_ELF" ui::settings::providers::picker --test-threads=1 --nocapture
taskset -c 7 "$NATIVE_TEST_ELF" ui::chat::mobile::options::tests --test-threads=1 --nocapture
taskset -c 7 "$NATIVE_TEST_ELF" ui::chat::mobile::picker::phone_reads_live_desktop_policy_only_from_the_addressed_window --exact --test-threads=1 --nocapture
taskset -c 7 "$NATIVE_TEST_ELF" ui::settings::models::choices::tests::suggestions_are_local_to_the_connection_and_do_not_revive_hidden_presets --exact --test-threads=1 --nocapture
taskset -c 7 "$NATIVE_TEST_ELF" ui::picker::tests --test-threads=1 --nocapture
taskset -c 7 "$NATIVE_TEST_ELF" primitives::model::tests::words_can_cross_group_and_label_but_not_rows --exact --test-threads=1 --nocapture
```
First four filters: expected 4 Picker, 6 mobile options (including #3227 effort test if composed), 1 addressed window, 1 suggestions registration =12 distinct. Last two adjacent shared model/search UI tests, verify exact registrations from fresh list. #3228 provider_auth and #3221 GIF filters on same ELF are specified separately.

Old640c local has neither c7 nor 99b commit objects and old remote crate is incompatible with current mobile wire additions; do not relaunch old exact main crate direct rustc replay blindly. Current 99b actual code/native tests pending. Resource preflight and isolation required separately prior to any grant.
