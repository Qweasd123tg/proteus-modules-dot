fn core_change_entries(count: usize) -> Vec<Value> {
    // Core's ordered Change struct, not a synthetic oversized entry list.
    // Modified files with a staged and unstaged edit to the same line are
    // legal partial rows, duplicated only in the presentation grouping.
    let entries: Vec<_> = (0..count)
        .map(|index| json!({
            "path": format!("src/file-{index:04}.rs"),
            "original": null,
            "status": "modified",
            "staged": (index % 3 == 0).then_some("modified"),
            "unstaged": "modified",
            "added": 1,
            "deleted": 1,
            "revision": format!("{:016x}", index + 1),
        }))
        .collect();
    assert!(count <= 1000);
    // Upper bound for each ordinary SHA-256 porcelain-v2 tracked record
    // (113-byte SHA-1 header + 48 for two wider OIDs + path + NUL).
    assert!(256 + entries.iter().map(|row| 162 + row.str("path").len()).sum::<usize>() <= 512 * 1024);
    entries
}

