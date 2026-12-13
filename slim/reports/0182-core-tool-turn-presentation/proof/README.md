# Воспроизведение на отдельных рабочих копиях

Контроль: Core `469b7e632b8c28f3151e50ee3928b2a48dfa3ae3` + 0178. Кандидат: тот же контроль + патч из отчёта. Ниже дополнительные тесты, не код продукта. Не коммитьте их в Core.

Из корня каждой свежей копии, указав абсолютный путь к этому каталогу и **разные** каталоги результатов:

```sh
set -eu
proof=/absolute/path/to/this/proof
out=/absolute/path/to/this-side-results
mkdir -p "$out"
d=crates/proteus-core/src/core
for name in presentation_probe split_route; do
  cp "$proof/$name.rs" "$d/$name.rs"
  printf '\n#[path = "%s.rs"]\nmod %s;\n' "$name" "$name" >> "$d/tool_terminal_binding_tests.rs"
done
export ARCH27_TRACE="$out/lifecycle.jsonl" ARCH27_SIZES="$out/sizes.txt"
python3 scripts/test.py -p proteus-core --lib tool_terminal_tests
wc -lc "$ARCH27_TRACE"
sha256sum "$ARCH27_TRACE"
cat "$ARCH27_SIZES"
```

Сравните две трассы через `cmp`. Повтор 92 результатов использует [стенд 0178](../../0178-core-tool-binding/proof/README.md), но уже на базе выше. Оба штатных запуска через `scripts/test.py` предложены для полноценного окружения, не выполнялись на ограниченном стенде.

Во время проверки использован прямой `rustc --test` с одинаковыми ранее собранными зависимостями, выбранными тестовыми модулями, без AppServer. Точные имена тестов и фактические хеши ниже. Условия: сымитированы политика, инструмент, запись и транспорт, процесс управления вызовом настоящий. Нормализация пропускает случайные метаданные оболочки события и убирает `duration_ms` из результата. Атрибуция проверяется по фактической привязке в каждой копии. Указатели, размещение объектов в куче, PSS и задержки не измерялись.


## Результаты

```text
events: 224 lines, 170338 bytes, both SHA256 f1868a2bff2903695d45e8f016cff804475135bc522c1b89fa42ae973c7a00d6
trace: 92 lines, 9038 bytes, both SHA256 570a14802ece7f5d575cc086c7f28e697a1e498776d30c67e7df8f25ed04ec71
0178
test result: ok. 29 passed; 0 failed; 0 ignored; 0 measured; 1 filtered out; finished in 0.09s
test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 29 filtered out; finished in 30.32s
ToolExecutionBinding 224
BoundTools 344
ModelExecutionBinding 216
agent+terminal 9296
agent 9296
detached 8216

candidate
test result: ok. 29 passed; 0 failed; 0 ignored; 0 measured; 1 filtered out; finished in 0.08s
test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 29 filtered out; finished in 30.29s
ToolExecutionBinding 200
BoundTools 320
ModelExecutionBinding 216
agent+terminal 9048
agent 9048
detached 7992

core::bound_model::tests::tool_authority::model_request_cannot_redefine_or_expose_policy_hidden_tools: test
core::bound_tools::tests::interactive_ask_keeps_local_tool_visible_but_hides_provider_hosted_tool: test
core::bound_tools::tests::truncate_utf8_adds_visible_notice_within_limit: test
core::bound_tools::tests::truncate_utf8_preserves_character_boundaries: test
core::extension_operations::tests::auxiliary_model_skips_recursive_hook_and_records_actual_hook_owner: test
core::extension_operations::tests::canceled_helper_records_terminal_error_under_parent_owner: test
core::extension_operations::tests::lifecycle_notifications_cannot_start_child_work: test
core::extension_operations::tests::nested_scheduling::cancellation_rejects_a_queued_sibling_before_any_child_effect: test
core::extension_operations::tests::nested_scheduling::parallel_sibling_callbacks_overlap_inside_a_serial_parent: test
core::extension_operations::tests::nested_scheduling::serial_child_can_await_a_serial_grandchild_without_reacquiring_parent_gate: test
core::extension_operations::tests::nested_scheduling::serial_sibling_fences_existing_and_later_parallel_callbacks: test
core::extension_operations::tests::nested_tools_honor_approval_and_reject_registry_cycles_with_new_call_ids: test
core::registry::tool_terminal_tests::absent_terminal_host_and_policy_denial_keep_nested_output_and_authority: test
core::registry::tool_terminal_tests::behavior_tool_boundary_denies_leaf_on_direct_and_nested_host_paths: test
core::registry::tool_terminal_tests::direct_nested_and_hook_terminals_use_exact_call_ids_and_one_live_row: test
core::registry::tool_terminal_tests::nested_terminal_execution_observes_parent_cancellation: test
core::registry::tool_terminal_tests::presentation_probe::arch27_presentation_lifecycle: test
core::registry::tool_terminal_tests::split_route::current_agent_and_captured_hook_keep_independent_routes: test
core::workflow_host::batch_tests::arch23_probe::arch23_limits_and_attribution: test
core::workflow_host::batch_tests::batch_queries_only_distinct_called_tools_and_still_authorizes_each_call: test
core::workflow_host::batch_tests::each_batch_recaptures_current_specs_and_visibility: test
core::workflow_host::batch_tests::empty_and_canceled_batches_do_not_query_unrelated_policy: test
core::workflow_host::batch_tests::private_hidden_unknown_and_serial_tools_keep_parallel_group_barriers: test
core::workflow_host::batch_tests::task_calls_between_ordinary_parallel_groups_keep_the_role_fence: test
core::workflow_host::batch_tests::task_groups_still_require_agent_role_eligibility: test
core::workflow_host::event_tests::worker_event_keeps_attribution_sink_error_and_cancellation: test
core::workflow_host::selection_tests::cancelled_selection_does_not_invoke_hooks: test
core::workflow_host::selection_tests::only_active_selection_hooks_read_agent_history: test
core::workflow_host::selection_tests::selection_snapshot_uses_one_fresh_policy_pass_and_host_owned_candidates: test
core::workflow_host::selection_tests::selection_without_model_or_conversation_filters_private_and_denied_tools: test

30 tests, 0 benchmarks
```
