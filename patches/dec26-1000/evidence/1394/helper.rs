fn old_retain<T>(by_id: &mut HashMap<String, T>, entries: &[Entry]) -> bool {
    let mut dropped_owners = false;
    if !by_id.is_empty() {
        let mut live = std::collections::HashSet::new();
        for image in entries.iter().flat_map(|row| &row.images) {
            let id = image.id.as_str();
            if by_id.contains_key(id) && live.insert(id) && live.len() == by_id.len() {
                break;
            }
        }
        if live.len() != by_id.len() {
            by_id.retain(|id, _| live.contains(id.as_str()));
            dropped_owners = true;
        }
    }
    dropped_owners
}
fn new_retain(
    by_id: &mut HashMap<String, Slot>,
    entries: &[Entry],
    positions: &HashMap<u64, usize>,
) -> bool {
    if by_id.is_empty() {
        return false;
    }
    // A sparse set of demanded owners can usually prove its survival from
    // the row index that reconciliation just built. It is only a witness:
    // duplicate image IDs or a removed/replaced row use the exact scan.
    let sparse = entries.len() >= 1024
        && by_id.len() <= entries.len() / 16
        && by_id.capacity() <= entries.len() / 8;
    if sparse && by_id.iter().all(|(id, slot)| {
            positions.get(&slot.row_key)
                .and_then(|&row| entries.get(row))
                .is_some_and(|row| row.key == slot.row_key && row.images.iter().any(|image| image.id == *id))
        })
    {
        return false;
    }
    let mut live = std::collections::HashSet::new();
    let count = by_id.len();
    'rows: for row in entries {
        for image in &row.images {
            let id = image.id.as_str();
            if let Some(slot) = by_id.get_mut(id)
                && live.insert(id)
            {
                if sparse {
                    slot.row_key = row.key;
                }
                if live.len() == count {
                    break 'rows;
                }
            }
        }
    }
    if live.len() == count {
        return false;
    }
    by_id.retain(|id, _| live.contains(id.as_str()));
    true
}
