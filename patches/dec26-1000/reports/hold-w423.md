# W423 — отрицательные результаты и дальнейшие проверки (30 декабря)

Не номер DOT. Не включать эксперименты в приложение. 

## Android — стабильные позиции строк в двусторонней очереди
База f30afdadf45aad7b1cb0d8cbbb4f2337d079a3e3; исходные gpui-lab/src/session.rs, gpui-lab/src/ui/transcript.rs, branding/wire.rs. Смысл: старый успешный prepend сдвигает все raw indices и вставляет в начало Vec<Row>. Прототип хранит стабильные координаты с wrapping origin и вставляет новые элементы в VecDeque, raw range декодируется на границе. Exact source-extracted проектор/Row/ToolGroup, mock Thread и минимальные поля Message (не полный продукт/не аппарат Android). Rust1.100.1 -O, 20 000 смешанных последовательностей, 16 983 admitted, 3017 fallback, 19 793 stable-tail comparisons, 60 000 anchor checks, ноль расхождений old/new включая memo и wrap. Row/StoredRow 40 B.
Семь same-image ABBA пар:
- 500×100 prepend sum 203.08→4.84 ms (paired −97.4%, 7/7).
- 2×100 prepend 4.13→3.86 µs (paired −9.3%, 6/7).
- Ordinary streaming 100/5000/50000 rows paired +62.5% / +38.6% / +61.6%; 2/7,1/7,1/7 побед соответственно. Lookup100 +17.6% (0/7), 50k +27.7% (1/7).
**Отброшено:** выигрыш длинной подгрузки не оправдывает устойчивый проигрыш обновления и чтения, нативный ListState не проверен, pinned gpui-pre unavailable in offline cache. Не публиковать продуктовый patch. Другой storage возможен только если сохраняет быстрый обычный tail/lookup, не усложнять без доказательств.
SHA256 fixture ed94ce95416cdc087297f606275f38b5aa4adc379a921e8ecb632e774d0043fb, parity 4afa2ed4d62aa7f04dd097a5491249bcec3aa701952cf404e546a9fbfd970b53, timing 25ded4dcc31f43defe4852d66b6013509778ee280bd602f09b3cec64142455f0. Source hashes session 8a8e11f927049d465c9d2a8820718b4074046558b0ce1fb20b4191721bc759c0, wire e95f05cd06a559de5154a519231219588e7436273618f52df31b2c4b8dd36b6d, transcript f4741016e55a3c62062f8afb976a67c87ad86bdcff5b2cae199e688dadf27cc7.

## Desktop Codex — size certificate for display JSON (not provider/IPC)
Base e4275495dc9f4ed2153f9e7c5ecfb0469cb1031e, src/agents/codex/projection.rs. V2/V3 long string escape upper-bound scan before real formatter shows late-overflow +24.5% CPU and +25.8% wall, abandoned. V4 no scan, conservative bounds 6×string byte length + quotes, 20 bytes integer, exact structural delimiters, nodes≤256; fallback literal stock. 27/27 exact projection tests with serde_json 1.0.152 preserve_order and actual Desktop pinned debug full features. 16KiB admitted phase −99.91%, 200 paths −97.72%, ordinary −91.23% wall; fallback noisy late overflow +20.27% wall CPU−0.01%, large ASCII +20.6% wall, A/A drift up to119%. HOLD until quieter controlled repeat or outlined proof preserving fallback. Not a performance regression diagnosis for product, no native/app claim. V4 SHA256 102d70e4f555de9db30738c5b7613a0fd2abec77e2416259d7c633be1ef6b367, pre608a3a0d1e5ae5f12bc030524926e2ff8dcaae63→863d9426fb5a93c40632bd0eca5ddc6e74fa6767. No code published as accepted.

## Desktop COW no-op checkpoint V1
After #1284, save_active guards immutable root Arc identity + all layout metadata (including closed navigation). V1 compares even unique map; actual 8-root unique metadata change +41.9% paired (0/7), reject V1. Candidate V2 limits guard to shared roots, still pending controls. Not a counted patch.
