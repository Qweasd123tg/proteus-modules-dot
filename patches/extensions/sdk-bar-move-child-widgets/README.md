# SDK расширений: не пересобирать уже готовые дочерние виджеты полосы
Keep the existing shared `bar` primitive and same wire shape; move already-owned child values into the array like stack/row do instead of serializing by reference with json!. Plan and Git still call the same SDK API with the same ordering; no receiving code or schema change. The existing invariant test now covers this builder.
 
96 SDK, 20 Plan and 65 Git tests via exact native compile with matching archived dependencies. 115 native Plan/Git fixture frames matched byte for byte (225 211 bytes). On a pure Plan details projection with 256 synthetic labels around 657 bytes, total requested allocations 1 097 939 → 692 372 B, allocation calls 10 507 → 6 155. This is synthetic render preparation, not frame time, transport, or app PSS.

96 проверок SDK также прошли вместе с ранее подготовленным analytics-session-picker. Проверены оба порядка применения патчей.

Применение в исходном репозитории: git am 0001-sdk-bar-move-child-widgets.patch
База: c490d8b4970525629c0626465de7f58468cc51fd
Коммит: 9f9856aa973c14cec654eb1b1276e89f48b8cbdc
Дерево: e16a7b911477261e4d928bd260e1433444c04676
