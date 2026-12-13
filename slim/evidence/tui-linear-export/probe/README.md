# Воспроизведение проверки ARCH19 (только в одноразовой копии)

1. В чистую копию Proteus-core `25bf8cb79af30285027117b12b5a025f7d122cbb` применить нужный вариант серии либо оставить исходную версию. Перейти в корень этой копии, задать `probe` абсолютным путём к папке с двумя проверочными файлами.
2. Добавить временные тестовые модули и собрать:

```bash
cat "$probe/arch19.rs" >> crates/proteus-tui/src/conversation.rs
cat "$probe/children.rs" >> crates/proteus-tui/src/children.rs
cargo test --locked -p proteus-tui --lib --no-run
```

3. Подставить путь к выведенному Cargo тестовому файлу в `bin`, затем отдельно запускать сценарии. Не включать сборку в замер и не запускать другие тесты в этом же процессе.

```bash
"$bin" --exact conversation::arch19::diff --nocapture > comparisons.log
grep '^AB ' comparisons.log > results.trace
wc -l results.trace
sha256sum results.trace
/usr/bin/time -v "$bin" --exact conversation::arch19::large --nocapture
```

Ожидается 330 строк на вариант; важно сравнить трассы и SHA-256 выдачи экспорта **между** вариантами одной конфигурации. Порядок сериализации может зависеть от набора Cargo features зависимостей. Штатный Cargo на конкретном компьютере может отличаться от автономной линковки rustc --test с готовыми зависимостями. На исходном стенде вместо внешнего time использовался системный wait4; нативные измерения Desktop не входят в сценарий.
