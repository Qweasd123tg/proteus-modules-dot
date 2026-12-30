# Proteus Desktop extensions — избыточная передача полной конфигурации (исследование, не патч)

## Что подтверждено по коду
При обновлении состояния сессии Desktop создаёт один state, включая shared Arc<ConfigSummary>. Это уже устраняет глубокую копию конфигурации на стороне производителя. Но каждый из подписавшихся работающих extension-runner получает полный state. Отсутствие необходимости в большинстве полей выясняется уже после разборки JSON в SDK. Один event cursor на runtime устраняет повтор одного event к нескольким окнам данного процесса, но не дублирование между разными расширениями.

На успешном control send сначала json_size::bounded использует serde_json::to_writer в Count (точный размер с лимитом), затем process::io::encode выполняет serde_json::to_writer в Vec, после чего кадр передаётся отдельному процессу. SDK inbox выполняет serde_json::from_slice, только затем проектирует состояние для пакета. Запретные/превышающие лимит кадры по-прежнему должны проверяться; не предлагаем ослаблять очереди.

Семь штатных manifest включают session_events: Context, Mode, Model, Plan, Quota, TPS, Usage. Типичный rate/TTFT meter обновляется максимум примерно дважды в секунду (REFRESH=500ms, dirty/expiry; если idle, нет такого потока). Другие state-события тоже возможны. Это не "на каждом токене", не все расширения обязательно активны.

## Потребители
По действующим project_session_state, шести пакетам не нужны обе большие таблицы моделей:
- Context: context.
- Usage: context.used, generation_metrics.ttft_samples.
- Plan: execution, active/last id и состояние.
- TPS: config.model, execution.active, activity.running_runs, generation_metrics.
- Quota: config.model, profile/config_path/config_files/module_epoch.
- Mode: config.session_settings, текущие полные mode/behavior_mode select rows и неизвестные non-select controls; row type select id=model отбрасывается целиком, включая options.
- Model, напротив, нуждается в model_options и model select, хотя и он отбрасывает ряд других больших config полей.

## Воспроизводимый расчёт (не живой benchmark)
Фактический комплектный OpenCode Go seed 26 737 байт, 32 chat models (без hidden rows); моделируем один активный каталог с alias opencode-go; reconstruct по read_chat_entries, append_discovered_options и render_catalog из точных pinned исходников, сериализуем только model_options и options для видимого model select. Вручную повторено root с реальным seed: compact UTF-8 JSON 8 696 + 5 072 = **13 768 байт**. Прочие поля и envelope не учитываются; реальные alias, active capability fields и каталоги отличаются.

```python
import json
j = json.load(open("catalog-seed.json"))
rows = []
for r in j["data"]:
    if r["type"] != "chat":
        continue
    name = r.get("name")
    label = name if isinstance(name, str) and name.strip() else r["id"]
    rows.append(dict(provider="opencode-go", name=r["id"], label=label,
                     description=r.get("description"), hidden=r.get("status")=="deprecated",
                     reasoning_efforts=r.get("capabilities",{}).get("reasoning",{}).get("effort",[]),
                     default_reasoning_effort=None))
opts = [dict(value=r["name"], name=r["label"], description=r["description"])
        for r in rows if not r["hidden"]]
enc = lambda x: len(json.dumps(x, ensure_ascii=False, separators=(",",":")).encode("utf-8"))
print(len(rows), enc(rows), len(opts), enc(opts), enc(rows)+enc(opts))
# 32 8696 32 5072 13768
```

Если **все шесть** потребителей реально запущены, подписаны на этот state и получают два обновления метрик в секунду, только эти две таблицы дали бы:
- 82 608 Б лишнего payload на state-событие;
- 165 216 Б/с (~161 КиБ/с), или ~94,5 МиБ cumulative payload за 10 минут;
- два прохода сериализации на успешную отправку и один парсинг на получателя.

Это условный расчёт передаваемых байт по конкретной реконструкции, **не измеренные IPC, CPU, RSS/PSS или RAM**, не утверждение о типичном профиле пользователя; не экстраполируем на все конфигурации. Не включены display_text, registered_tools и другие более крупные опциональные поля.

## Рекомендация (согласовать с владельцем контрактов/IPC)
Вместо новой прокладки/жёстко прошитых имён штатных пакетов дать расширению опциональную декларацию необходимых полей/подполей state; default существующих manifests неизменён (полный state). Согласовать version/required-feature negotiation, старый Desktop/новый manifest, SDK fallback и сохранение unknown/opaque controls. SDK оставляет собственную защитную projection; producer строит одну точную ограниченную проекцию для одинакового набора полей, не сериализует отсутствующие большие части. Не изменять state semantics, отсутствующее vs null, очередь, лимиты, command_result или права. Для реального подтверждения собрать synthetic profile Go (32 модели), сравнить whole state/filtered exact payload; trace rate dirty/nonrate, число реально работающих процессов, bytes on pipe, sender serialize CPU, receiver parse CPU/Pss_Anon, idle, small config, state-only/entry consumers, unknown external extension (полная прежняя wire), быстрые смены модели/квоты/режима/подписки. Подтвердить одинаковый результат UI/плагинов. В рамках данного исследования никаких изменений контракта, кодеки, pins, Forge и рабочие ветки не затронуты. Не считать отдельным numbered patch.

## Точные исходники
Desktop base `8b32381fb8574bc27bc17dc9d0a85f717e201ea4` (прочитан AGENTS):
- src/ui/chats.rs `0796a9f6ad0e36cdfcae7765f4120f85c127eccc`; chats/session_projection.rs `46dd25e2b884c4e6c3e65215a15b1267f7b9e770`;
- src/ui/chat/generation_metrics.rs `ee669790ab481edd7c671219bd225bfafa451d54`, pump.rs `8610807822e7509f0c232e5b5355b8de2fdc9dc3`;
- src/ui/extensions/declarative/runtime/scopes.rs `792e16134625bfeffdc816fff07f69a9cc10931f`, host.rs `e3810b80faa08caf065ecf5e9d00f0336fcbc67a`;
- src/declarative/session.rs `c05df37f892d5d65a9c9690ff86423099ab5fca5`, manifest.rs `a322a6e05c305d4fdca7f56bf4295ebeb9ca35b3`, process.rs `6a26400940ac82dd4a74b7ff344a88cd2d45087b`, process/io.rs `6525066782bdad16b846f0af341c97a2f88077eb`, src/json_size.rs `c57aa69ca1d82e050ee30810988a01541dce0d7b`.
Extensions base `deee58d276b56ec0b390fb5df99057ad2c4d9738` (прочитан AGENTS):
- sdk/src/host/inbox.rs `7d370d7f3b562b409c05ea298a74165ff4a9b394`, sdk/src/host.rs `77a62e0447eab960377ae8a49ebf7816e717e38a`;
- packages/context/src/main.rs `d53dd399290224a3dc3de68a5008421e1c3ee582`, usage `6133d667f1b4bf3ca9dffb149c7a270b91fa808c`, plan/src/cache.rs `a38a868c2eb53ad622cc9421acbef487519cbf45`, tps `df696cecf2af06048ee90a802e8278ba42700a01`, quota `61aadcade5d2d2572cd3c38097e4f538fc0a88e6`, mode `9e551b4735f3a7ab2f862ebf4c71c1e7ba2f6504`, model `0c59f3d19643a757349b8abd46d63bc7db1fd81f`.
Modules pinned seed `39eb835452a5b0143de381b64ecb114158ef4075`, model/model-pack/src/adapters/openai/go/catalog-seed.json blob `336a900eb8a54754dd0d9eb132da300627d69547`, SHA256 `4a89b8e263579aa60a66f114d91c0919640bd3d9cbae363c738a4a125eda61b1`; sibling catalog.rs `56534221eee7ca310b5eb1f5ead0a5da834dab20`.
Desktop Core contracts pin `d897559b8649eb3a775c55ee1622443a9131371e`, app_protocol/config.rs `cb328ea2df09186a4dc4e7e760e0b623c8869c8b`, settings.rs `28d25188790b2b4ffafe846abd4c70d0bd54f68c`; app_server/model_selection.rs `d0bd229d8a60803fea212e34d3d25f19f976b587`, session_settings.rs `2c535da138374066f8c628cf6a8a2a3809360f91`, config_summary.rs `69ce48cd32b3cc7b2f2d501886594ebd48328ddf`.
