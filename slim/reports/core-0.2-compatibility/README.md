# Source checks for Proteus 0.2.0

Core main `4ea55a2a` uses `proteus.component/v1` and slot contract v1. Published Desktop `784ffa11` and Modules `cf544e60` still pin Core `f39b64d1`; the old SDK expects `v3` exactly. Source inspection shows a handshake mismatch if mixed. The old pinned tuple has not changed. The release metadata check additionally rejects just swapping the Core SHA, then rejects a Core/Desktop version mismatch, then a Modules/Desktop version mismatch. See the separate release metadata probe receipt. No real mixed-version startup or new release build was run.

Until aligned, keep the previous bundle and a copy of profiles/chats. Ordinary portable source discovery can prefer overrides or sibling checkouts, unlike explicit release pins. Profile updates in Core 0.2 add `schema_version=1`; reuse original saved profiles for rollback rather than feeding new files to the old reader. Desktop extensions are a distinct protocol; their current 4 is not the process protocol or the proposed new extension handshake value.

Source apply/reverse only on Core 0.2: seven ready patches (#0212, #0215, #0228, #0230, #0232, #0234, #0238) plus the separate TUI partial-confirmation patch. All changed files have identical source blobs where those diffs apply. This is not retesting the new release.
