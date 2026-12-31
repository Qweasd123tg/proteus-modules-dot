// Exact physical subset of current Android Thread owner.
// No cursor, validation, marker, disclosure, live-slide or UI claim.
use crate::wire::{ChildLink, Message, ToolLayout, TurnInfo};
use std::collections::VecDeque;

#[derive(Default)]
pub struct OldArchive {
    pub rows: VecDeque<Message>,
}
impl OldArchive {
    fn reserve_rows(&mut self, additional: usize) {
        if self.rows.capacity() - self.rows.len() < additional {
            // Allow several prepends to reuse the allocation without doubling
            // retained capacity once a long history is already open.
            let spare = (self.rows.len() / 8).min(1024);
            self.rows.reserve_exact(additional + spare);
        }
    }

    const PREHASHED_PAGE_ROWS: usize = 100;
    pub fn prepend(&mut self, messages: Vec<Message>) {
        let count = messages.len();
        self.reserve_rows(count);
        // Actual commit_prepend branch; only its page.messages binding differs.
        if (16..=Self::PREHASHED_PAGE_ROWS).contains(&count) && count <= self.rows.len() {
            self.prepend_display_page(messages);
        } else {
            for mut row in messages.into_iter().rev() {
                // History can render inline text, never a live detail handle.
                if let Some(layout) = &mut row.tool_layout {
                    layout.watch = None;
                }
                self.rows.push_front(row);
            }
        }
    }

    #[inline(never)]
    fn prepend_display_page(&mut self, mut messages: Vec<Message>) {
        for row in &mut messages {
            if let Some(layout) = &mut row.tool_layout {
                layout.watch = None;
            }
        }
        // Capacity is already reserved, and the new suffix is no larger
        // than the existing deque. Bulk-copy that suffix, then rotate only
        // those new rows to the front; the older backing storage stays put.
        let count = messages.len();
        self.rows.extend(messages);
        self.rows.rotate_right(count);
    }
    // Modeled archive-intake owner, not the real live->archive slide, which
    // already owns its rows and strips watches in place.
    pub fn append(&mut self, mut messages: Vec<Message>) {
        self.reserve_rows(messages.len());
        for row in &mut messages {
            if let Some(layout) = &mut row.tool_layout { layout.watch = None; }
        }
        self.rows.extend(messages);
    }
    pub fn truncate(&mut self, keep: usize) {
        if keep >= self.rows.len() { return; }
        self.rows.truncate(keep);
        // Exact capacity retirement predicate on an actual rewind.
        if self.rows.capacity() > self.rows.len().saturating_mul(2).max(1024) {
            self.rows.shrink_to_fit();
        }
    }
    pub fn clear(&mut self) { self.rows = VecDeque::new(); }
}
impl Message {
    pub(crate) fn heap_bytes(&self) -> usize {
        fn optional(value: &Option<String>) -> usize {
            value.as_ref().map_or(0, String::capacity)
        }
        let Message {
            id, text, child, tool_name, tool_status, tool_layout, tool_span: _, turn,
            role: _, streaming: _, outside_context: _, prefix: _, timestamp_ms: _,
        } = self;
        let layout = tool_layout.as_ref().map_or(0, |layout| {
            let ToolLayout { chain, parent, watch: _, calls: _, patch: _, lines: _ } = layout;
            optional(chain) + optional(parent)
        });
        let child = child.as_ref().map_or(0, |child| {
            let ChildLink { title, watch: _, id: _ } = child;
            title.capacity()
        });
        let turn = turn.as_ref().map_or(0, |turn| {
            let TurnInfo { model, input_tokens: _, cached_input_tokens: _, output_tokens: _, tps: _ } = turn;
            model.capacity()
        });
        id.capacity() + text.capacity() + optional(tool_name) + optional(tool_status) + layout + child + turn
    }
}
