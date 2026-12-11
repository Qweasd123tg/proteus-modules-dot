# Probe the actual cold, projected open and its asynchronous cache write

Core base: `1f2dd17e279212ecd23acd61732758c390b496b8`. Dot reference: `aa114b9dc001f5ac855018f5fd75a5a17d30e148`. No prerequisite. `ready.patch` SHA-256: `04cebede0c92c6559f71bb4d9805a38e01c4c803f61220eb22f9b639e0742db9`. Both touched files applied cleanly to exact source and matched the edited files byte-for-byte.

**This is instrumentation; no production RAM or latency reduction is claimed.** The matched, previously recorded headless codec-stack runs on 50,000 messages give Core **288.1, 287.9 and 278.9 MiB PSS at the simultaneous tree peak** (294987, 294803, 285643 KiB). This does not identify Rust objects. At this stage it would be premature to attribute the peak to the async writer or remove one of two serialized authorities.

**Observed route, not an assumption.** The W272 model-lane trace for the real 50k fixture returned `projection=None` from `OpenDisplaySnapshot`, then used ordinary `ReadRecords`. Thus coexistence of projected canonical and display results is a possible path, NOT what was established for these measured peaks. The fallback consumes the typed record into a semantic fold, usage/context accumulators and optional staging. A single record contains the 50k-message history. It is not yet known whether the peak occurs decoding this first large record, folding/staging it or later rendering the history. The complete projected route also remains instrumented for other profiles. Do not equate a source-level overlap with measured PSS.

**New markers, only with `memory-diagnostics`.** The fallback now opens `storage.snapshot.validate_records`, samples `storage.snapshot.first_record_live` before folding the first ordinary record, and emits `storage.snapshot.records_validated` after the scan and optional stage finalization. Its scope ends on return including errors. The alternative projected read begins `storage.display.projected_open`; `storage.display.validated_response` means the first typed result has returned; `storage.display.first_record_live` is sampled before staging the first valid display record, when canonical and display data coexist; `storage.display.records_scanned` is after that scan and attempted spool finalization. The scope ends on every return, and an empty stream never claims a first record. In the distinct blocking task, `startup.display.background_publish` begins on the writer's own thread, a sample records whether `projection.save` succeeded, and the scope ends after pending-owner release/allocator trim. Failed publication still retains the source-addressed pending transcript as before. Existing `startup.display.cache_publish.begin` covers the synchronous route only.

Build the diagnostic variant of the pinned Core with Cargo feature `memory-diagnostics` (package `proteus-core`, binary `proteus`), then enable `PROTEUS_MEMORY_TRACE` at an absolute writable path or use the existing harness switch. Running just the switch on the stock feature-off binary produces no internal file. Reuse the same seed, module binaries and observer lifetime. Join trace `pid,wall_time_ns` to sampled `samples.jsonl` wall times; distinguish fallback first_record_live/records_validated from the alternative projected path, later rendering, and the background writer. If a short peak falls between samples, report that uncertainty. Core trace RSS/allocator fields are NOT whole-tree PSS. No content, identifiers, paths, or one-log-per-message in new markers.

**Native focused verification.** Exact patched `open_projected_display` body, exact worker closure and unchanged production diagnostic sink, with inert storage/runtime stand-ins and the worker executed on a separate OS thread. Compared feature-off, feature-on and unwritable-output variants across success, unsupported feature, no projection, I/O failure, wrong response variant, empty display, interrupted scan and failed publish: **24/24**. Return outcomes and whether the pending view survives matched; only one marker for the first of five records; distinct thread scope IDs; no body canary in output; stock-feature build creates no trace even with an explicit output path. No full Core/portable/GUI build or new real trace in this lane. No change to authorization, redaction, source identities, or on-disk data.

Fallback correction: the three exact feature-gated probe blocks from validate_snapshot were compiled into an isolated success/empty/failure loop (not a real semantic fold); one first-record sample and proper return/error phases, with feature off, feature on and unusable output: 9/9 further cases, 33/33 focused cases total. No real traced 50k rerun for this candidate.


## Что ещё проверили без продуктовой правки

- Штатный JSONL-воркер с #1380 через стандартный IPC: отказ от готовой
  display-проекции оставлял около 223 МиБ PSS. Во время передачи 31,2 МиБ
  обычного ReadRecords и после неё наблюдалось 223–224 МиБ, после
  ReleaseSnapshot оставалось около 9 МиБ в изолированном прогоне.
  Это не тот же самый показатель, что пиковый PSS всего дерева.
- Точный построитель ответа уже переносит типизированные сообщения,
  но затем всё равно держит полное JSON-дерево. В отдельном стенде
  живые аллокации при готовности ответа были 157,9 МБ с деревом и 41,2 МБ
  с лабораторной сборкой компактного кадра; байты совпали. Продуктовый
  вариант надо ещё проверить на ограничении всего кадра, отмене, порядке
  и ошибках транспорта. Этот прототип не включён в пачку.
- В отдельном штатном HTTP-тесте на частом опросе квоты два
  незадействованных воркера (контекст и workflow) живут до 36–40 секунд
  вместо 15,5 с и удерживают около 3 МиБ PSS. Редкий запрос не воскрешает
  эти воркеры, но при необходимости запускает саму модель заново.
  Убирать продление срока целиком нельзя; нужна привязка к реально
  запрошенному экспорту. Выигрыш обычного GUI не измерен.
