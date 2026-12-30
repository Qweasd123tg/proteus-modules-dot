# A0065: Асинхронное владение потоками вместо блокирующих цепочек обёрток

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Android 11f74d3392d860ec3059b56e142a620bb7694d55  
**Пути:** `native/src/transport.rs:21–45,146–202 runtime block_on; gpui-lab/src/ui/link.rs:519+ watch std thread; remote/prefetch.rs:347+ sleeping scheduler thread`

## Причина
Read wrappers block_on each chunk, watch/prefetch and foreground worker threads wait on same I/O runtime.

## Минимальная работа и архитектурный срез
One async owner per stream, bounded decode lane separate from Tokio I/O tasks and cancellation handles; keep two runtime I/O threads, exact deadlines.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
spawn_stream_owner(transport, cancel, decode_lane);
// bounded channel; decoding not on I/O event loop
```

## Инварианты, зона и эксперимент
No wire edits, coordinate shared internal transport API if others affected. Preserve parser backpressure, deadlines, per-frame completion/cancel, no locks over IO. 10min idle/active watch, high RTT, concurrent prefetch/send/back, native stack PSS/threads/CPU/battery and ordinary single chat.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 1MiB reply with 64KiB reads+EOF:17 blocking block_on entries→0 outer entries (17 async awaits still required); 2 dedicated sleeping threads potentially removed only if shared decode lane doesn't replace, existing2 Tokio threads stay. No reserved stack-as-PSS claim.
