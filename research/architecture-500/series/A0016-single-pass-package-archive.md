# A0016: Хешировать артефакт одновременно с упаковкой

**Статус:** исследовательский эскиз (не готовый продуктовый патч).  
**База:** Modules 1e0ffcfcfccfdf8a30d082943f7e9eadff38e38c  
**Пути:** `package.py::_stage_archive (repo root, outside currently authorized tool scope)`

## Причина
Build artifacts already have hash receipt; stage copy→hash staged bytes→read again into ZIP creates intermediate file and multiple full passes.

## Минимальная работа и срез
Stream source into disposable ZIP entry while hashing exactly the same bytes, compare receipt before metadata/atomic publication.

## Эскиз реализации
Псевдокод, не компилируемый diff. Не меняет продукт до проверки и согласования зоны.

```rust
// conceptual streaming algorithm; keep existing Python build language
while let Some(chunk) = source.next()? { digest.update(chunk); zip.write_all(chunk)?; }
verify_receipt(digest)?; atomic_publish_only_when_complete();
```

## Инварианты и эксперимент
Approval for repo-root packaging script before changes; not Forge/pins. Preserve deterministic extracted bytes and metadata, permissions/time/order, receipt SHA, rollback and cancellation, no changes to installed generation. Measure I/O bytes/syscalls, disk peak, cold/warm wall/CPU; corrupted source receipt failure.

## Уровень доказательства
FTLC-inspired removal of intermediate stage, not a production patch.

## Численный потенциал

**Расчётный сценарий, не замер Proteus:** 100 МиБ artifact: copy+staged hash+ZIP=300 МиБ logical reads+100 МиБ stage writes→100 МиБ reads+0 stage writes, −200/−100 МиБ и −100 МиБ temp disk. Receipt verification and ZIP output unchanged; cache not physical IO.
