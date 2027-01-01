// Standalone V2A hybrid archive owner feasibility, NOT a Thread integration.
// Preserve the flat old physical owner through the existing 4096-row
// speculative-prefetch policy boundary; the number is NOT a foreground cap.
// Current session.rs:219 PREFETCH_ARCHIVE_ROWS=4096, unchanged externally.
use crate::{old::OldArchive, packed::CompactArchive, strip_watch, wire::Message};

pub const PACK_ARCHIVE_AFTER: usize = 4096;

pub enum ArchiveV2 {
    Flat(OldArchive),
    Packed(CompactArchive),
}
impl Default for ArchiveV2 {
    fn default() -> Self { Self::Flat(OldArchive::default()) }
}
impl ArchiveV2 {
    pub fn len(&self) -> usize {
        match self {
            Self::Flat(a) => a.rows.len(),
            Self::Packed(a) => a.len(),
        }
    }
    pub fn mode(&self) -> &'static str {
        match self {
            Self::Flat(_) => "flat",
            Self::Packed(_) => "packed",
        }
    }
    fn promote(flat: &mut OldArchive) -> CompactArchive {
        // Every row is already admitted, including stripped watch handles.
        // Move the old deque itself, then consume its owned exact iterator.
        // No cloned Message/String, no intermediate wire Vec collection.
        let rows = std::mem::take(&mut flat.rows);
        assert!(rows.len() <= PACK_ARCHIVE_AFTER);
        let mut packed = CompactArchive::default();
        packed.append_owned(rows.into_iter());
        packed
    }
    pub fn append(&mut self, mut incoming: Vec<Message>) {
        match self {
            Self::Flat(flat) => {
                let len = flat.rows.len().checked_add(incoming.len()).expect("archive length");
                if len <= PACK_ARCHIVE_AFTER {
                    flat.append(incoming);
                    return;
                }
                let mut packed = Self::promote(flat);
                strip_watch(&mut incoming);
                packed.append(incoming);
                assert_eq!(packed.len(), len);
                *self = Self::Packed(packed);
            }
            Self::Packed(packed) => {
                strip_watch(&mut incoming);
                packed.append(incoming);
            }
        }
    }
    pub fn prepend(&mut self, mut incoming: Vec<Message>) {
        match self {
            Self::Flat(flat) => {
                let len = flat.rows.len().checked_add(incoming.len()).expect("archive length");
                if len <= PACK_ARCHIVE_AFTER {
                    flat.prepend(incoming);
                    return;
                }
                let mut packed = Self::promote(flat);
                strip_watch(&mut incoming);
                packed.prepend(incoming);
                assert_eq!(packed.len(), len);
                *self = Self::Packed(packed);
            }
            Self::Packed(packed) => {
                strip_watch(&mut incoming);
                packed.prepend(incoming);
            }
        }
    }
    pub fn truncate(&mut self, keep: usize) {
        match self {
            Self::Flat(flat) => flat.truncate(keep),
            Self::Packed(_) if keep == 0 => *self = Self::default(),
            // No down-migration or threshold thrash on a nonempty rewind.
            Self::Packed(packed) => packed.truncate(keep),
        }
    }
    pub fn clear(&mut self) {
        match self {
            Self::Flat(flat) => flat.clear(),
            Self::Packed(_) => *self = Self::default(),
        }
    }
}
