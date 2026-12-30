# A0004: Согласованные изменения дерева вместо полных снимков

**Статус:** исследовательский эскиз (не готовый продуктовый патч).  
**База:** Desktop 640c101dd84a7333fa5d7c69e92f236d7501d243; Extensions 3c7dc2ac7e807c42d93db4c94d3239df0113e9bb  
**Пути:** `Desktop src/ui/extensions/declarative/{view.rs,runtime.rs,render.rs}; Extensions sdk/src/widget_primitives.rs; Desktop src/declarative/protocol.rs`

## Причина
SharedColumn serializes full children despite retained prefix; Desktop decodes root Node, installs frame, prepares/prunes field/image ownership, then traverses the node tree even when one subtree changed. RenderDone is completion, not acceptance.

## Минимальная работа и срез
Use stable semantic node identity and acknowledged root revision; changed subtree/removed IDs only, host retains unchanged nodes.

## Эскиз реализации
Псевдокод, не компилируемый diff. Не меняет продукт до проверки и согласования зоны.

```rust
enum ViewEdit { ReplaceRoot { rev:u64, root: Node }, Patch { base:u64, rev:u64, ops: Vec<NodeEdit> } }
// next request advertises actually installed revision, not RenderDone
```

## Инварианты и эксперимент
Protocol/SDK owner approval required. Preserve duplicate identity, focus/selection, actions, geometry, ownership/charge, original full document limits, stale/rehost/cancel/error sequence. Benchmark 10k nodes, one leaf, append and move/remove; exact final tree/pixels/interaction, wire/CPU/PSS and frame p95.

## Уровень доказательства
Related A0003 source transport, independent output-tree cost. No measured win yet.
