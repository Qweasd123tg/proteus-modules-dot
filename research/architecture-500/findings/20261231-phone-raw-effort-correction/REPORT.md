# Paired phone picker: preserve raw provider reasoning-effort identity (correction only)

**SOURCE GO as a standalone correctness candidate; uncounted in optimization series.** No new compiler/test execution, product-source edit, application checkout, publication or speed/RAM claim. Desktop clean baseline `c7b0e3d525535edc74eb17daf7a584e51366251c`, pinned Core `d897559b8649eb3a775c55ee1622443a9131371e`. Scope only `src/ui/chat/mobile/options.rs` and its tests. Exact candidate SHA-256 `150eb6c02bc31f39f4bad3f56161bad21bc31897ff71325fc2a0c2a9b5d0ad02`, stable patch-id `e191a5bd157ab428e9f0965c5fa5e99c898513d3`. Pre/post/reverse Git blobs checked, strict isolated forward/reverse applicability passed:

- `options.rs`: `7eb55f83f184c528fcba0360b0abcb55567d6724` → `890950dc9d9b91b6130be4e263d02537c6dd44bb`; reverse exact preimage.
- `options/tests.rs`: `fe739848ad1d8daf10fb16289dcaa7f95dcdfe42` → `1076f566fd25bffb9ed68a65b4a8f3cf30f5809c`; reverse exact preimage.

## Actual producer/consumer and defect

The actual compatible API-key `/models` metadata parser (`model/model-pack/src/adapters/openai/api_catalog.rs::Efforts::read`, checked cached Modules source `39eb835452a5b0143de381b64ecb114158ef4075`) accepts provider-defined effort strings or an object's `effort` field, trims, rejects empty/control-containing strings, deduplicates exact names and preserves first order. It reserves neither `effort:` nor `_default` as raw names. Core's actual pinned `crates/proteus-contracts/src/contracts/process_model.rs:53–81` `ModelCatalog::validate` checks nonblank unique raw names and default membership, not a fixed vocabulary or reserved prefix. Thus `low`, `effort:low`, `_default` (and even `effort:`) are legal distinct raw values. Core `app_server/model_selection.rs:58–79` transfers `reasoning_efforts` into `ModelOption` without decoding a prefix. These fields are model selection metadata, not authorization.

Core `app_server/session_settings.rs:126–200` constructs a separate active `reasoning_effort` select: one `_default` sentinel followed by `format!("effort:{raw}")` for each offered raw level. Values corresponding to the example are `_default`, `effort:low`, `effort:effort:low`, `effort:_default`. Core mutation `strict_effort` at 519–534 strips exactly one `effort:` prefix and verifies membership in admitted raw choices; only the literal unencoded `_default` value means reset. Configured/discovered raw names and encoded session settings are different namespaces.

Current Desktop phone `Menu::catalog` (options.rs:276–332) routes both raw catalog names and encoded active select values through one `effort_id(level)` / `level != "_default"` callback. It conflates raw `effort:low` with `low` and drops raw `_default`; an inactive model never has its active select to partially repair these names. Even on the active model, combining the incorrectly decoded raw rows with the encoded rows can give wrong order/identity. The phone's editor response is a distinct `PickerCatalog`; not a fallback select. `Menu::change` chooses the fresh revision and index of the projected model/effort, then `ProviderPicker::set_effort` persists the raw name in a model's `hidden_efforts` set. Desktop active settings already filter using exactly-once `effort_id(&item.value)`. The bug is that the editor can hide a different raw ID, or omit a legal one.

## Narrow correction

Only change `Menu::catalog` to add raw `route.reasoning_efforts` verbatim and decode active session select values exactly once, skipping only its literal `_default` sentinel. Shared callback still filters empty names and deduplicates exact names in first-seen order, retaining visibility preference checks. Neither route admission/hidden model grouping nor `Menu::settings`, old `Menu::efforts`, `Menu::update`, `set_picker` permission/revision checks, actual setting mutation nor provider/connection authority changes. No new wire fields, generated types, pin or protocol changes. A corrected catalog's revision digest can differ because its actual names/order differ: old stale indexed clicks must fail as before. Old persisted hidden names stay as stored; do not guess which alias a prior erroneous click intended or migrate preferences. This is a semantic correction, not an optimization measurement.

Added test `raw_effort_names_are_not_decoded_as_session_select_values` constructs actual typed raw `low/effort:low/_default` and encoded select sentinel/values. Covers both active `one` and inactive `v2`, exact names/order, hiding each raw ID independently, unchanged active select for inactive-model edits, correct filtering and selection value on becoming active, refusal to submit the hidden encoded choice, re-enable/cleanup. Existing ordinary low/high and stale-click tests stay. No compile/test run; future native standalone and composed tests necessary. Optional additional raw `effort:` and legacy unprefixed select receiver case may be added independently with tests, not needed for this source decision.

## Independent composition check and recommendation

Relevant independent performance candidates are `effort-update` SHA `2dab94114f7b5dc1e3df584e06b14fdfb8896cd8db77efc729603d2d6f5cd8d7` and `catalog-retirement` SHA `3f00e9004389086db3d258eec710fb2b56b2d32b58a6c699867a05e34266775b` (neither counted by this review). Both already have identical two-order composed source blobs options `2597e594634675780928f118a1752fb63a4030f3`, tests `3c01e25f5f0208f7ff7f552fbedd77910907d798`.

Read-only `git apply --check` against each existing two-order composed snapshot: raw candidate's **production-only** selection passes both hunks at shifted locations (251/273, -35 lines) in both orders. Full patch fails the test EOF hunk because the effort-update adds a test and changes the preceding old-method assertion. This is an expected explicit rebase requirement, not a production conflict. More importantly, the raw new test calls `active_menu.update(...)`, which does not exist after effort-update replaces `Menu::update` with `update_option(config, policy, id, value)`. Retirement only removes duplicate legacy model choice buffers after typed decode, neither raw effort catalog nor active reasoning select touched. No logical production dependency between the three.

When composing after effort-update, preserve the raw test assertions and migrate only that test call to:

```rust
assert!(matches!(
    update_option(&active_config, &changed, "reasoning_effort".into(), format!("effort:{level}")),
    Err(Error::Stale)
));
```

`active_menu` remains used for `settings()`. Append both independent test functions rather than force-applying conflicting EOF context. Compose on exact accepted base and report new hashes, strict forward/reverse and test native combined. Do not edit the existing standalone patch solely to fit unaccepted sibling work. The source-only raw fix should not be counted as a speed/RAM/architecture patch and does not authorize any Core/Modules/IPC changes.
