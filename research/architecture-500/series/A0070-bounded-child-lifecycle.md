# A0070: Общий проверяемый жизненный цикл дочерних процессов

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Modules 1e0ffcfcfccfdf8a30d082943f7e9eadff38e38c  
**Пути:** `context_provider/rg-capture/src/lib.rs (306f0eb9…) capture_with_interval; tool/git-tools/src/lib.rs (c7b295a1…) start_pipe_readers/wait_with_timeout/read_limited; exit_wait.rs`

## Причина
rg and git duplicate process ownership/wait/kill/reap/pipe management but observable cap/exit/timeout policies differ.

## Минимальная работа и архитектурный срез
First pure lifecycle transition model + private policy implementations; share coordination only where invariant proven, not command or sandbox/security.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
enum Event { Exit, ParserReady, Deadline, Cancelled, ReaderError }
let next = Lifecycle::transition(state, event, &operation_policy);
```

## Инварианты, зона и эксперимент
rg-capture out of authorized path: approval for edits. rg early cap/kill, exit1=no matches, stderr8KiB; git drains exact lengths/timeout/cancel priority. Preserve child reaped exactly once, descendant-held pipe and launch/thread failures, portability. Wakeups/helper stack PSS, status/error parity; consolidation not guaranteed speed.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** Current rg/git use2 reader threads/invocation; shared pure state machine remains2→2 with same I/O, no immediate speed/RAM claim. Separately authorized event-driven FD target2→0 requires platform/security/lifecycle proof. Code/lifecycle simplification first.
