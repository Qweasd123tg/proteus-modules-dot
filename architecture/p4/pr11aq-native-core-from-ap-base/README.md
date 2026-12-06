# P4 / PR11aq: Pass the actual AP base to a separate Core process

The Modules fixture stages a genuine stock JSONL session with two messages and a saved setting, closes its writer, and emits the AP SQLite artifact plus the private owner pin and independently observed stock Resume. A separate native Core test process reads the sealed base against the externally supplied pin digest, checks the complete stock Resume and metadata receipt, and hands the verified seed to the existing selected runtime. The normal handler receives one synthetic `/send`, the real selected Modules worker commits it, and a local Reference model supplies the answer. A separate SQLite read of the closed worker output compares the committed terminal body and exact ordered messages to the runtime result.

This adds only **synthetic native fixtures**. No public manifest, writer authorization, production selector, installed command, or normal profile changes. Selected Core is a distinct OS process, but HTTP is exercised through Core's dispatcher, not a network socket. The independent SQLite read is not a second Core launch. The verified metadata is not used to silently choose a profile. No authoritative migration marker is written.

## Reproduction

Apply the Modules patch after AP, and the Core patch after AM (the only intervening product branch changes are the Modules-side AN–AP stages). The Core offline witness links the exact AP RecordStore source under the unchanged AM Cargo dependency overlay; the fixture-only compile cfg is `proteus_sqlite_http_fixture`.

1. Build `session-storage` libtests from the verified Modules tree with the coordinated lock. Run the ignored exact `service::handoff::base::tests::capture_owner_verified_base_for_separate_core` with `PROTEUS_TEST_AP_BASE_OUTPUT` set to a fresh canonical private directory. This emits the producer's `resume-base.sqlite`, `owner-pin.json`, and separate stock `stock-resume.json`.
2. Compute the owner-pin SHA-256 independently of the database. Calculate the stock etags over compact JSON with sorted object keys. Save the base-side inputs read-only. Use a new private writable artifact directory and known local Reference/selected Modules binaries.
3. Run the ignored exact `app_server::http::tests::migrated_text::socket::paired_process::genesis_first_send::independently_staged_resume_base_advances_one_selected_turn` in the new Core libtest executable. Pass the same AP input directory and `PROTEUS_TEST_AP_OWNER_PIN_SHA256`, independent `PROTEUS_TEST_MIGRATED_TEXT_SEED_SHA256` and `PROTEUS_TEST_ORDINARY_HISTORY_SHA256`, plus the existing private artifact/module test settings.
4. Once that process and its writer have exited, check a WAL-aware copy of its SQLite output. One opened attempt and one terminal must exist. The final transcript is precisely the unchanged source pair plus one new pair.

See [native check](checks/native-check.json).
