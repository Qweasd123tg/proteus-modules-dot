# Desktop release: detect truncated final clause in vendored MIT notices

Desktop 97b0cf76ef8d664cb888bf399030db1a493a71ac; Dot inventory 52a8160deb7c72116ff255309f9ffd3a63f2c377. The release gate for Extensions invokes Desktop's checker. It already requires vendored crates explicitly declaring MIT to keep their upstream LICENSE file, but its required text stopped at “NONINFRINGEMENT.” If the file ends there, the check printed “licenses ok” although the entire final sentence was missing.

Extend the existing normalized phrase list to include that final sentence. The permissions, copyright, source discovery and symlink checks stay in place. No license text, manifest, product binary or archive changes; this is not a general legal compliance scanner.

* Exact pinned Extensions ae71d632df28529516de7e886ac72f80bac494a1: its vendored mermaid-rs-renderer-0.3.1 Cargo.toml and LICENSE (SHA-256 57ed7943c34463678a150769d4a4f6c95d2a190fe2c1977f74bc883492c94b86) plus root notices in a tiny temporary workspace. Ran the real Python checker as a process. The unchanged and rewrapped/recased cases passed on both versions. Three fixtures losing the final sentence, some middle words or the last word were incorrectly accepted **3/3 before, 0/3 after**. Missing grant still rejected. No actual upstream notice was defective here.
* Extended existing test reproduces both previously missing diagnostics on stock. Python 3.12 standalone license suite 12/12; after adjacent #0624 (Cargo workspace inheritance flag) 13/13; same 6-case CLI matrix on the stack. No Cargo or full release performed, no performance claim.
* Source and Dot deduplicated; #0686 is a separate Portable component license file-selection check. git diff --check and exact-index patch applicability passed.
