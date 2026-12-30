# A0030: Потоковый архивный поиск без удержания целого блока

**Статус:** исследовательский эскиз, не принятый патч.  
**База:** Modules 1e0ffcfcfccfdf8a30d082943f7e9eadff38e38c  
**Пути:** `context_provider/rg-search/src/archive.rs::read_block/scan (blob 33606f56…)`

## Причина
Keeps up to 2MiB contiguous block, validates UTF8, searches/query, rescans line counts then slices output.

## Минимальная работа и архитектурный срез
Bounded scan state with UTF8 carry, query overlap, line number, before/after excerpt ring and staged hits. Continue admitted block to EOF/cap for exact bad-tail rollback.

## Эскиз
Псевдокод, не компилируемый diff.

```rust
scan_block(fd.take(cap), &mut staged, host)?;
if valid_full_admitted_input { chunks.extend(staged); }
```

## Инварианты, зона и эксперимент
Shared physical provider scope approval. First hit per line, exact 50-hit bounds, invalid incomplete scalar only at cap, CRLF/bareCR/UTF8, every split, malformed tail after hit, budget/cancel/dirfd policy/error precedence. 32MiB fixture, PSS/CPU/read bytes. No early validity shortcut.

**Уровень доказательства:** аудит актуальных исходников. Нет измеренного ускорения всего приложения или принятого изменения.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** Admitted2MiB archive block main scratch2 097 152→65 536 B (−1,9375 МиБ, −96,875%) + UTF8/query/ring + ≤50 excerpts (≤29 100 B payload under proposed bound). All up to32MiB still consumed/validated; output retention unchanged.
