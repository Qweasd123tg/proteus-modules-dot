# W227 Modules — one cursor for escaped workspace directory names

Modules `da7b5949fea15e1ce89d961e13f71bfa892040e7`; patch SHA-256 `d0002b9fe234ec25c4d17f222c350a4a0cc832a573de9a8a524f974af1965710`.

The storage path codec tracked its byte position manually and maintained the same invalid-escape diagnostic in three places (short escape, invalid high digit, invalid low digit). A single byte iterator now advances by a plain byte or a whole escape. Invalid pairs return the same error from one branch. Ordinary names remain borrowed; uppercase-only hex, canonical UTF-8 spelling, component and canonical-filesystem validation remain unchanged. No path format or permission changes.

**Checks:** forward/reverse apply on a clean pinned tree. Offline Rust 1.95, complete production workspace_dir module with local anyhow; two focused native tests per arm, no full crate build. 55,389 outcome comparisons (including owned/borrowed result, actual content, and full error text) covered malformed/truncated pairs, all ASCII byte pairs and short mixed Unicode inputs. Digest `cb356f99346fda73109956a817ee6c487151d2aea4782545d0fd656dbb2077a4` on both sides. A real Unix filesystem fixture checked encoded-name round trips, canonical aliases and the root, and rejection of invalid single components. No speed or whole-application claim; no upstream writes.
