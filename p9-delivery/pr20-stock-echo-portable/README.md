# P9 / PR20: упаковка штатного Echo и запуск после распаковки

Штатный `package.py` из Modules `83d532b72a8c0fbfa5af44930242f2a7ec94e7ec` дважды упаковал [Echo, собранный с нуля по Cargo.lock](../pr20-stock-echo-sdk). В обоих случаях использовалась одна и та же проверенная копия исполняемого файла (SHA-256 `fa4641c99e3ee9532d8724663343a6dfa4ad44e6d364178e651efc8926683fcc`). Входной манифест для внешнего примера и индекс артефакта подготовлены стендом, упаковщик запущен штатно с `--no-build --profile dev`.

Оба ZIP по 9 461 123 байта содержат ровно четыре файла: исполняемый `echo`, манифест, лицензию и сведения о происхождении. Содержимое файлов совпадает побайтно между прогонами; SHA самих архивов различаются. В двух новых каталогах после распаковки строгая проверка Tool v7 дала `hello: world` и отклонила число как аргумент `text` именно на проверке схемы.

Повторить: взять точную ревизию Modules выше, [отчёт исходной сборки](../pr20-stock-echo-sdk/README.md), её Echo и conformance CLI, и копию smoke с [уточнением проверки ошибки](../pr20-public-sdk-echo-observer/0001-smoke-require-schema-error.patch). Затем:

```sh
python3 -B check.py --modules-repo /path/to/modules \
  --elf /path/to/proteus-rust-tool-example --conformance /path/to/proteus-component-conformance \
  --smoke /path/to/strict/smoke.py --build-receipt ../pr20-stock-echo-sdk/README.md \
  --output /path/to/new-empty-location
```

[Прогон 1](run1.json) · [Прогон 2](run2.json). Контрольная сумма в манифесте относится к бинарнику, а не удостоверяет подпись пакета или сведения о происхождении. Проверены упаковка и запуск распакованного модуля, не установка, обновление или весь Portable. В Git только текстовые материалы.
