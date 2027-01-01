// Isolated archive ownership feasibility prototype. Not an integrated patch.
// Build only in a separate future fixture against the exact Android wire.rs.
// All wire decoding/admission/authority stays outside this representation.
use crate::wire::{ChildLink, HistoryCursor, Message, Role, ToolLayout, TurnInfo};
use std::{collections::{VecDeque, vec_deque}, iter::FusedIterator, ops::Range};

const BLOCK_ROWS: usize = 100;

#[derive(Default)]
struct Columns {
    prefixes: Vec<HistoryCursor>,
    children: Vec<ChildLink>,
    tool_names: Vec<String>,
    tool_statuses: Vec<String>,
    layouts: Vec<ToolLayout>,
    spans: Vec<Range<usize>>,
    turns: Vec<TurnInfo>,
}

// A zero slot denotes absence; a positive slot is a one-based block-local
// column index. Each column has at most BLOCK_ROWS entries, by construction.
struct Core {
    id: String,
    text: String,
    role: Role,
    streaming: bool,
    outside_context: bool,
    timestamp_ms: Option<i64>,
    prefix: u8,
    child: u8,
    tool_name: u8,
    tool_status: u8,
    layout: u8,
    span: u8,
    turn: u8,
}

fn put<T>(column: &mut Vec<T>, value: Option<T>) -> u8 {
    match value {
        None => 0,
        Some(value) => {
            assert!(column.len() < BLOCK_ROWS);
            column.push(value);
            u8::try_from(column.len()).expect("block-local column index")
        }
    }
}

fn field<T>(column: &[T], slot: u8) -> Option<&T> {
    if slot == 0 {
        None
    } else {
        Some(&column[usize::from(slot) - 1])
    }
}

impl Core {
    fn take(message: Message, c: &mut Columns) -> Self {
        // Destructure every field: new wire fields must not silently vanish.
        let Message {
            id, role, text, streaming, outside_context, prefix, child,
            timestamp_ms, tool_name, tool_status, tool_layout, tool_span, turn,
        } = message;
        Self {
            id, text, role, streaming, outside_context, timestamp_ms,
            prefix: put(&mut c.prefixes, prefix),
            child: put(&mut c.children, child),
            tool_name: put(&mut c.tool_names, tool_name),
            tool_status: put(&mut c.tool_statuses, tool_status),
            layout: put(&mut c.layouts, tool_layout),
            span: put(&mut c.spans, tool_span),
            turn: put(&mut c.turns, turn),
        }
    }
}

/// A borrowed archived row. No string copy, no large reconstructed Message,
/// no capability change. Immutable borrow prevents mutation while in use.
#[derive(Clone, Copy)]
pub struct ArchivedRow<'a> {
    core: &'a Core,
    columns: &'a Columns,
}
impl<'a> ArchivedRow<'a> {
    pub fn id(self) -> &'a String { &self.core.id }
    pub fn text(self) -> &'a String { &self.core.text }
    pub fn role(self) -> &'a Role { &self.core.role }
    pub fn streaming(self) -> bool { self.core.streaming }
    pub fn outside_context(self) -> bool { self.core.outside_context }
    pub fn timestamp_ms(self) -> Option<i64> { self.core.timestamp_ms }
    pub fn prefix(self) -> Option<&'a HistoryCursor> { field(&self.columns.prefixes, self.core.prefix) }
    pub fn child(self) -> Option<&'a ChildLink> { field(&self.columns.children, self.core.child) }
    pub fn tool_name(self) -> Option<&'a String> { field(&self.columns.tool_names, self.core.tool_name) }
    pub fn tool_status(self) -> Option<&'a String> { field(&self.columns.tool_statuses, self.core.tool_status) }
    pub fn tool_layout(self) -> Option<&'a ToolLayout> { field(&self.columns.layouts, self.core.layout) }
    pub fn tool_span(self) -> Option<&'a Range<usize>> { field(&self.columns.spans, self.core.span) }
    pub fn turn(self) -> Option<&'a TurnInfo> { field(&self.columns.turns, self.core.turn) }

    /// Test/validation oracle, including the actual session.rs::same_row
    /// signed-zero footer equivalence rule. Not a new production equality path.
    pub fn same_wire(self, wire: &Message) -> bool {
        self.id() == &wire.id
            && self.role() == &wire.role
            && self.text() == &wire.text
            && self.streaming() == wire.streaming
            && self.outside_context() == wire.outside_context
            && self.prefix() == wire.prefix.as_ref()
            && self.child() == wire.child.as_ref()
            && self.timestamp_ms() == wire.timestamp_ms
            && self.tool_name() == wire.tool_name.as_ref()
            && self.tool_status() == wire.tool_status.as_ref()
            && self.tool_layout() == wire.tool_layout.as_ref()
            && self.tool_span() == wire.tool_span.as_ref()
            && self.turn() == wire.turn.as_ref()
            && self.turn().and_then(|t| t.tps).map(f64::to_bits)
                == wire.turn.as_ref().and_then(|t| t.tps).map(f64::to_bits)
    }
}

struct Block {
    rows: VecDeque<Core>,
    columns: Columns,
}
impl Block {
    fn new(capacity: usize) -> Self {
        // The known page batch can reserve just its common slots without
        // prescanning optional fields. A one-row first block need not reserve
        // 100 slots. Optional columns start unallocated.
        assert!((1..=BLOCK_ROWS).contains(&capacity));
        Self { rows: VecDeque::with_capacity(capacity), columns: Columns::default() }
    }
    fn reserve_batch(&mut self, count: usize) {
        assert!(count <= BLOCK_ROWS - self.len());
        if self.rows.capacity() - self.rows.len() < count {
            self.rows.reserve_exact(count);
        }
    }
    fn len(&self) -> usize { self.rows.len() }
    fn full(&self) -> bool { self.len() == BLOCK_ROWS }
    fn get(&self, row: usize) -> Option<ArchivedRow<'_>> {
        Some(ArchivedRow { core: self.rows.get(row)?, columns: &self.columns })
    }
    fn range(&self, range: Range<usize>) -> BlockRows<'_> {
        BlockRows { rows: self.rows.range(range), columns: &self.columns }
    }
    fn push_front(&mut self, message: Message) {
        assert!(!self.full());
        let core = Core::take(message, &mut self.columns);
        self.rows.push_front(core);
        if self.full() { self.seal(); }
    }
    fn push_back(&mut self, message: Message) {
        assert!(!self.full());
        let core = Core::take(message, &mut self.columns);
        self.rows.push_back(core);
        if self.full() { self.seal(); }
    }
    fn seal(&mut self) {
        self.rows.shrink_to_fit();
        self.shrink_fields();
    }
    fn shrink_fields(&mut self) {
        // At most once per newly full block (again after a later rewind),
        // no additional pass over row payload. Capacity is not guaranteed
        // equal to len by shrink_to_fit; actual allocator measurement needed.
        let c = &mut self.columns;
        c.prefixes.shrink_to_fit();
        c.children.shrink_to_fit();
        c.tool_names.shrink_to_fit();
        c.tool_statuses.shrink_to_fit();
        c.layouts.shrink_to_fit();
        c.spans.shrink_to_fit();
        c.turns.shrink_to_fit();
    }

    fn truncate(&mut self, keep: usize) {
        assert!(keep <= self.len());
        if keep == self.len() { return; }
        // The last block may contain entries from both prepend and slide.
        // Sparse column order is not necessarily row order. Drop only the
        // retired fields; remap surviving local indexes, no owned clone.
        self.rows.truncate(keep);
        compact_column(&mut self.columns.prefixes, &mut self.rows, |r| &mut r.prefix);
        compact_column(&mut self.columns.children, &mut self.rows, |r| &mut r.child);
        compact_column(&mut self.columns.tool_names, &mut self.rows, |r| &mut r.tool_name);
        compact_column(&mut self.columns.tool_statuses, &mut self.rows, |r| &mut r.tool_status);
        compact_column(&mut self.columns.layouts, &mut self.rows, |r| &mut r.layout);
        compact_column(&mut self.columns.spans, &mut self.rows, |r| &mut r.span);
        compact_column(&mut self.columns.turns, &mut self.rows, |r| &mut r.turn);
        self.shrink_fields();
    }
}

fn compact_column<T>(
    column: &mut Vec<T>,
    rows: &mut VecDeque<Core>,
    slot: impl for<'r> Fn(&'r mut Core) -> &'r mut u8,
) {
    if column.is_empty() { return; }
    let mut keep = [false; BLOCK_ROWS + 1];
    for core in rows.iter_mut() {
        let n = usize::from(*slot(core));
        if n != 0 {
            assert!(n <= column.len());
            assert!(!keep[n]);
            keep[n] = true;
        }
    }
    let mut remap = [0u8; BLOCK_ROWS + 1];
    let mut old = 0usize;
    let mut next = 0u8;
    column.retain(|_| {
        old += 1;
        if keep[old] {
            next += 1;
            remap[old] = next;
            true
        } else {
            false
        }
    });
    for core in rows.iter_mut() {
        let s = slot(core);
        if *s != 0 {
            let fresh = remap[usize::from(*s)];
            assert_ne!(fresh, 0);
            *s = fresh;
        }
    }
}

/// Archive-only physical owner. Never replaces the live wire Message lane
/// or changes the logical prefetch budget. Call only after host/planner
/// admission and authority validation; this is not a new decoder.
#[derive(Default)]
pub struct CompactArchive {
    blocks: VecDeque<Block>,
    len: usize,
}
impl CompactArchive {
    pub fn len(&self) -> usize { self.len }
    pub fn is_empty(&self) -> bool { self.len == 0 }

    pub fn push_front(&mut self, message: Message) {
        // The caller can admit any size: we split locally, no assumption
        // that an external wire producer obeys our physical block limit.
        let len = self.len.checked_add(1).expect("archive length");
        if self.blocks.front().is_none_or(Block::full) {
            self.blocks.push_front(Block::new(1));
        }
        self.blocks.front_mut().expect("new/front block").push_front(message);
        self.len = len;
    }
    pub fn push_back(&mut self, message: Message) {
        let len = self.len.checked_add(1).expect("archive length");
        if self.blocks.back().is_none_or(Block::full) {
            self.blocks.push_back(Block::new(1));
        }
        self.blocks.back_mut().expect("new/back block").push_back(message);
        self.len = len;
    }
    /// Oldest-to-newest source rows. Only physical ownership is handled.
    /// Reserve common slots from known batch length; no metadata prepass.
    pub fn prepend(&mut self, messages: Vec<Message>) {
        let final_len = self.len.checked_add(messages.len()).expect("archive length");
        let mut source = messages.into_iter();
        while source.len() != 0 {
            if self.blocks.front().is_none_or(Block::full) {
                self.blocks.push_front(Block::new(source.len().min(BLOCK_ROWS)));
            }
            let b = self.blocks.front_mut().unwrap();
            let count = (BLOCK_ROWS - b.len()).min(source.len());
            b.reserve_batch(count);
            for _ in 0..count { b.push_front(source.next_back().unwrap()); }
            self.len += count;
        }
        assert_eq!(self.len, final_len);
    }
    pub fn append(&mut self, messages: Vec<Message>) {
        self.append_owned(messages.into_iter());
    }
    // A one-time hybrid cutover takes ownership of the old VecDeque's
    // existing iterator directly, without collecting an intermediate Vec.
    pub(crate) fn append_owned<I: ExactSizeIterator<Item = Message>>(&mut self, mut source: I) {
        let final_len = self.len.checked_add(source.len()).expect("archive length");
        while source.len() != 0 {
            if self.blocks.back().is_none_or(Block::full) {
                self.blocks.push_back(Block::new(source.len().min(BLOCK_ROWS)));
            }
            let b = self.blocks.back_mut().unwrap();
            let count = (BLOCK_ROWS - b.len()).min(source.len());
            b.reserve_batch(count);
            for _ in 0..count { b.push_back(source.next().unwrap()); }
            self.len += count;
        }
        assert_eq!(self.len, final_len);
    }
    /// Keep a logical prefix; drop removed blocks without scanning them.
    /// A partial boundary block owns at most 100 rows and can compact in place.
    pub fn truncate(&mut self, keep: usize) {
        if keep >= self.len { return; }
        if keep == 0 { self.clear(); return; }
        let mut remove = self.len - keep;
        while remove != 0 {
            let count = self.blocks.back().expect("nonempty suffix").len();
            if remove >= count {
                drop(self.blocks.pop_back());
                self.len -= count;
                remove -= count;
            } else {
                self.blocks.back_mut().unwrap().truncate(count - remove);
                self.len -= remove;
                remove = 0;
            }
        }
        assert_eq!(self.len, keep);
        // Retire large block-descriptor backing on major rewind.
        if self.blocks.capacity() > self.blocks.len().saturating_mul(2).max(16) {
            self.blocks.shrink_to_fit();
        }
    }
    pub fn clear(&mut self) {
        // Clear full owner, including allocation of former block descriptors.
        self.blocks = VecDeque::new();
        self.len = 0;
    }

    // All internal blocks are full. At most first/last are partial, including
    // after a backwards rewind; a one-block archive is handled by first_len.
    fn locate(&self, raw: usize) -> Option<(usize, usize)> {
        if raw >= self.len { return None; }
        let first = self.blocks.front()?.len();
        if raw < first {
            return Some((0, raw));
        }
        let remaining = raw - first;
        Some((1 + remaining / BLOCK_ROWS, remaining % BLOCK_ROWS))
    }
    pub fn get(&self, raw: usize) -> Option<ArchivedRow<'_>> {
        let (block, row) = self.locate(raw)?;
        self.blocks.get(block)?.get(row)
    }
    pub fn range(&self, range: Range<usize>) -> ArchiveIter<'_> {
        assert!(range.start <= range.end && range.end <= self.len);
        let remaining = range.end - range.start;
        if remaining == 0 {
            return ArchiveIter {
                front: None, middle: self.blocks.range(0..0), back: None, remaining,
            };
        }
        let (first, first_at) = self.locate(range.start).unwrap();
        let (last, last_at) = self.locate(range.end - 1).unwrap();
        if first == last {
            return ArchiveIter {
                front: Some(self.blocks[first].range(first_at..last_at+1)),
                middle: self.blocks.range(0..0), back: None, remaining,
            };
        }
        let f = &self.blocks[first];
        let b = &self.blocks[last];
        ArchiveIter {
            front: Some(f.range(first_at..f.len())),
            middle: self.blocks.range(first+1..last),
            back: Some(b.range(0..last_at+1)),
            remaining,
        }
    }
    pub fn iter(&self) -> ArchiveIter<'_> { self.range(0..self.len) }
}

struct BlockRows<'a> {
    rows: vec_deque::Iter<'a, Core>,
    columns: &'a Columns,
}
impl<'a> Iterator for BlockRows<'a> {
    type Item = ArchivedRow<'a>;
    fn next(&mut self) -> Option<Self::Item> {
        Some(ArchivedRow { core: self.rows.next()?, columns: self.columns })
    }
    fn fold<B, F>(self, init: B, mut f: F) -> B
    where F: FnMut(B, Self::Item) -> B {
        let Self { rows, columns } = self;
        rows.fold(init, |acc, core| f(acc, ArchivedRow { core, columns }))
    }
}
impl<'a> DoubleEndedIterator for BlockRows<'a> {
    fn next_back(&mut self) -> Option<Self::Item> {
        Some(ArchivedRow { core: self.rows.next_back()?, columns: self.columns })
    }
    fn rfold<B, F>(self, init: B, mut f: F) -> B
    where F: FnMut(B, Self::Item) -> B {
        let Self { rows, columns } = self;
        rows.rfold(init, |acc, core| f(acc, ArchivedRow { core, columns }))
    }
}

/// Locate the range edges once. Hold the actual deque iterator for current
/// blocks, avoiding per-row block lookup, division and raw index translation.
/// Mixed next/next_back consume disjoint ranges and the remaining count.
pub struct ArchiveIter<'a> {
    front: Option<BlockRows<'a>>,
    middle: vec_deque::Iter<'a, Block>,
    back: Option<BlockRows<'a>>,
    remaining: usize,
}
impl<'a> Iterator for ArchiveIter<'a> {
    type Item = ArchivedRow<'a>;
    fn next(&mut self) -> Option<Self::Item> {
        if self.remaining == 0 { return None; }
        loop {
            if let Some(row) = self.front.as_mut().and_then(BlockRows::next) {
                self.remaining -= 1;
                return Some(row);
            }
            if let Some(block) = self.middle.next() {
                self.front = Some(block.range(0..block.len()));
                continue;
            }
            let row = self.back.as_mut().and_then(BlockRows::next).expect("range cursor");
            self.remaining -= 1;
            return Some(row);
        }
    }
    fn size_hint(&self) -> (usize, Option<usize>) {
        (self.remaining, Some(self.remaining))
    }
    fn fold<B, F>(self, mut init: B, mut f: F) -> B
    where F: FnMut(B, Self::Item) -> B {
        let Self { front, middle, back, .. } = self;
        if let Some(rows) = front { init = rows.fold(init, &mut f); }
        for block in middle {
            init = block.range(0..block.len()).fold(init, &mut f);
        }
        if let Some(rows) = back { init = rows.fold(init, &mut f); }
        init
    }
}
impl<'a> DoubleEndedIterator for ArchiveIter<'a> {
    fn next_back(&mut self) -> Option<Self::Item> {
        if self.remaining == 0 { return None; }
        loop {
            if let Some(row) = self.back.as_mut().and_then(BlockRows::next_back) {
                self.remaining -= 1;
                return Some(row);
            }
            if let Some(block) = self.middle.next_back() {
                self.back = Some(block.range(0..block.len()));
                continue;
            }
            let row = self.front.as_mut().and_then(BlockRows::next_back).expect("range cursor");
            self.remaining -= 1;
            return Some(row);
        }
    }
    fn rfold<B, F>(self, mut init: B, mut f: F) -> B
    where F: FnMut(B, Self::Item) -> B {
        let Self { front, middle, back, .. } = self;
        if let Some(rows) = back { init = rows.rfold(init, &mut f); }
        for block in middle.rev() {
            init = block.range(0..block.len()).rfold(init, &mut f);
        }
        if let Some(rows) = front { init = rows.rfold(init, &mut f); }
        init
    }
}
impl ExactSizeIterator for ArchiveIter<'_> {}
impl FusedIterator for ArchiveIter<'_> {}

#[cfg(test)]
mod tests {
    use super::*;
    use uuid::Uuid;

    fn plain(i: usize) -> Message {
        Message {
            id: format!("saved-{i}"),
            role: match i % 3 { 0 => Role::User, 1 => Role::Assistant, _ => Role::System },
            text: format!("row {i}"),
            streaming: false, outside_context: i % 11 == 0,
            prefix: None, child: None, timestamp_ms: Some(i as i64),
            tool_name: None, tool_status: None, tool_layout: None,
            tool_span: None, turn: None,
        }
    }
    fn turn(i: usize) -> TurnInfo {
        TurnInfo {
            input_tokens: Some(i as u64), cached_input_tokens: Some(2),
            output_tokens: Some(3), tps: Some(if i % 2 == 0 { -0. } else { 0. }),
            model: "model".into(),
        }
    }
    fn shaped(i: usize) -> Message {
        let mut m = plain(i);
        match i % 7 {
            0 => {} // ordinary user/assistant
            1 => { m.role = Role::Assistant; m.turn = Some(turn(i)); }, // completed footer
            2 => {
                // Intact archived call with layout, one bounded span, no watch.
                m.role = Role::Tool; m.text = "exec_command · completed".into();
                m.tool_name = Some("exec_command".into());
                m.tool_status = Some("completed".into());
                m.tool_span = Some(i..i+1);
                m.tool_layout = Some(ToolLayout {
                    watch: None, chain: Some(format!("saved-{i}")), parent: None,
                    calls: None, patch: Some((2, 1)), lines: Some(3),
                });
            }
            3 => {
                // Reasoning member can have chain but no tool payload.
                m.role = Role::Reasoning;
                m.tool_layout = Some(ToolLayout { chain: Some(format!("saved-{i}")), ..ToolLayout::default() });
                m.tool_span = Some(i..i+1);
            }
            4 => {
                // Receiver continuation shape; valid display text, nonnil
                // address fields. Admission authority is not simulated.
                m.prefix = Some(HistoryCursor {
                    watch: Uuid::from_u128(1), epoch: Uuid::from_u128(2),
                    before: i+1, text_end: Some(17),
                });
            }
            5 => {
                m.role = Role::Tool;
                m.text = "child · completed".into();
                m.child = Some(ChildLink {
                    watch: Uuid::from_u128(3), id: Uuid::from_u128(i as u128 + 4),
                    title: "child".into(),
                });
                m.tool_status = Some("completed".into());
                m.tool_span = Some(i..i+1);
            }
            _ => {
                // Receiver-only field-combination control, not a Desktop
                // producer claim. Ownership must not strip or reinterpret it.
                m.role = Role::System;
                m.prefix = Some(HistoryCursor {
                    watch: Uuid::from_u128(1), epoch: Uuid::from_u128(2),
                    before: i+1, text_end: Some(17),
                });
                m.child = Some(ChildLink {
                    watch: Uuid::from_u128(3), id: Uuid::from_u128(4),
                    title: "receiver-only child".into(),
                });
                m.tool_name = Some(String::new());
                m.tool_status = Some("status".into());
                m.tool_layout = Some(ToolLayout {
                    watch: Some(Uuid::from_u128(5)), chain: Some(String::new()),
                    parent: Some("parent".into()), calls: Some(1),
                    patch: Some((0, 0)), lines: Some(0),
                });
                m.tool_span = Some(i..i+1);
                m.turn = Some(turn(i));
            }
        };
        m
    }
    fn check_column<T>(column: &[T], rows: &VecDeque<Core>, slot: impl Fn(&Core) -> u8) {
        let mut seen = [false; BLOCK_ROWS + 1];
        for row in rows {
            let n = usize::from(slot(row));
            if n != 0 {
                assert!(n <= column.len());
                assert!(!seen[n]);
                seen[n] = true;
            }
        }
        assert_eq!(seen.into_iter().filter(|&v| v).count(), column.len());
    }
    fn check(a: &CompactArchive, o: &VecDeque<Message>) {
        assert_eq!(a.len(), o.len());
        assert_eq!(a.is_empty(), o.is_empty());
        assert_eq!(a.blocks.is_empty(), o.is_empty());
        assert!(a.get(o.len()).is_none());
        assert!(a.get(usize::MAX).is_none());
        let mut sum = 0;
        for (i, b) in a.blocks.iter().enumerate() {
            assert!((1..=BLOCK_ROWS).contains(&b.len()));
            if i > 0 && i+1 < a.blocks.len() { assert!(b.full()); }
            sum += b.len();
            check_column(&b.columns.prefixes, &b.rows, |r| r.prefix);
            check_column(&b.columns.children, &b.rows, |r| r.child);
            check_column(&b.columns.tool_names, &b.rows, |r| r.tool_name);
            check_column(&b.columns.tool_statuses, &b.rows, |r| r.tool_status);
            check_column(&b.columns.layouts, &b.rows, |r| r.layout);
            check_column(&b.columns.spans, &b.rows, |r| r.span);
            check_column(&b.columns.turns, &b.rows, |r| r.turn);
        }
        assert_eq!(sum, a.len());
        for (i, m) in o.iter().enumerate() { assert!(a.get(i).unwrap().same_wire(m)); }
        assert!(a.iter().zip(o).all(|(r,m)| r.same_wire(m)));
        assert!(a.iter().rev().zip(o.iter().rev()).all(|(r,m)| r.same_wire(m)));
        for begin in (0..=a.len()).step_by(13) {
            let end = (begin+211).min(a.len());
            let mut p = a.range(begin..end);
            let mut q = o.range(begin..end);
            while q.len() != 0 {
                assert_eq!(p.len(), q.len());
                let (r,m) = if q.len()%2 == 0 {
                    (p.next().unwrap(), q.next().unwrap())
                } else {
                    (p.next_back().unwrap(), q.next_back().unwrap())
                };
                assert!(r.same_wire(m));
            }
            assert_eq!(p.len(), 0);
            assert!(p.next().is_none() && p.next_back().is_none());
        }
        assert!(a.range(a.len()..a.len()).next().is_none());
    }
    #[test]
    fn ownership_moves_text_and_optional_fields_without_reconstructing_wire() {
        let mut m = shaped(6);
        m.id.reserve(200); m.text.reserve(500);
        let children_ptr = m.child.as_ref().unwrap().title.as_ptr();
        let layout_ptr = m.tool_layout.as_ref().unwrap().parent.as_ref().unwrap().as_ptr();
        let turn_ptr = m.turn.as_ref().unwrap().model.as_ptr();
        let id = m.id.as_ptr(); let text = m.text.as_ptr();
        let mut a = CompactArchive::default();
        a.push_front(m);
        let r = a.get(0).unwrap();
        assert_eq!(r.id().as_ptr(), id);
        assert_eq!(r.text().as_ptr(), text);
        assert_eq!(r.child().unwrap().title.as_ptr(), children_ptr);
        assert_eq!(r.tool_layout().unwrap().parent.as_ref().unwrap().as_ptr(), layout_ptr);
        assert_eq!(r.turn().unwrap().model.as_ptr(), turn_ptr);
        assert!(r.same_wire(&shaped(6)));
        let mut opposite = shaped(6);
        opposite.turn.as_mut().unwrap().tps = Some(0.);
        assert!(!r.same_wire(&opposite));
    }
    #[test]
    fn bidirectional_page_blocks_partial_rewind_and_clear_are_exact() {
        let mut a = CompactArchive::default();
        let mut o = VecDeque::new();
        check(&a, &o);
        for (start, count, front) in [
            (900, 37, false), (800, 98, true), (1000, 174, false),
            (700, 1, true), (300, 333, true), (1200, 100, false),
            (100, 1, true), (1300, 7, false), (1310, 100, false),
        ] {
            let page: Vec<_> = (start..start+count).map(shaped).collect();
            if front {
                for m in page.iter().rev() { o.push_front(m.clone()); }
                a.prepend(page);
            } else {
                o.extend(page.iter().cloned()); a.append(page);
            }
            check(&a, &o);
        }
        for keep in [773, 701, 201, 100, 99, 35, 1, 0] {
            a.truncate(keep); o.truncate(keep); check(&a, &o);
            if keep > 0 {
                // Refill after partial-column compaction, with both row-end
                // orientations. A block can be full then become partial.
                let front = shaped(10_000+keep);
                let back = shaped(20_000+keep);
                o.push_front(front.clone()); o.push_back(back.clone());
                a.push_front(front); a.push_back(back); check(&a, &o);
            }
        }
        a.append((0..333).map(shaped).collect());
        a.clear(); o.clear(); check(&a, &o);
    }
    #[test]
    fn ordinary_and_sparse_legal_shapes_keep_no_absent_field_slots() {
        let mut a = CompactArchive::default();
        a.append((0..5000).map(plain).collect());
        assert_eq!(a.blocks.len(), 50);
        assert!(a.blocks.iter().all(|b|
            b.columns.prefixes.capacity() == 0 && b.columns.children.capacity() == 0
            && b.columns.tool_names.capacity() == 0 && b.columns.tool_statuses.capacity() == 0
            && b.columns.layouts.capacity() == 0 && b.columns.spans.capacity() == 0
            && b.columns.turns.capacity() == 0));
        assert!(a.iter().zip(0..5000).all(|(r,i)| r.same_wire(&plain(i))));
        let mut actual = CompactArchive::default();
        let mut expected = VecDeque::new();
        for i in 0..5000 {
            let m = shaped(i);
            if !matches!(i % 7, 4 | 6) {
                expected.push_back(m.clone()); actual.push_back(m);
            }
        }
        check(&actual, &expected);
        // Actual full-budget text continuation shape, kept as only one
        // special row so the mixed shape control does not fabricate many
        // large text owners. The cursor text_end addresses omitted prefix.
        let mut fragment = shaped(4);
        fragment.text = "x".repeat(96 * 1024);
        let text_ptr = fragment.text.as_ptr();
        expected.push_front(fragment.clone());
        actual.push_front(fragment);
        assert_eq!(actual.get(0).unwrap().text().as_ptr(), text_ptr);
        check(&actual, &expected);
    }
}
