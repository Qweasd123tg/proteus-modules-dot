# #0735 alternative for stacks including #0705 and/or #0709

Desktop base `97b0cf76ef8d664cb888bf399030db1a493a71ac`, Dot `b1c71707169a147421101ce109b7c6869e52e1c5`. Read #0705/#0709/#0735 from the pinned Dot tree. The original #0735 (SHA-256 `6cccb1b934aff15a7d5f61380f8620c4cfe6f5a4fa299aac2ab9c78b8dc742ab`) applies on stock and after #0709, but fails at the `external.rs` **test insertion** after #0705. #0705 and #0735 both use the same neighboring test as their insertion anchor. The two product changes do not conflict.

Use **one** #0735 diff, not both. The alternative moves #0735's unchanged regression test beside a different existing test. The production edits and regression assertions are unchanged; it is not another feature or count. Verified each permutation independently from the exact base with temporary Git indexes, both `git apply --cached --check --whitespace=error` and actual apply:

| Earlier patches | Alternative applied | Native isolated tests |
| --- | --- | --- |
| none | yes | 79/79 |
| #0705 | yes | 80/80 |
| #0709 | yes | 80/80 |
| #0705 then #0709 | yes | 81/81 |

Native tests used the exact resulting transcript and turn-copy sources, the real stock tests and W163 cases, synthetic Codex page transport and bounded Chat state. Includes the combined overlap-page, anchor-text, ID-set and click-at-middle checks. No workspace build, provider connection or GUI. Alternative SHA-256: `74534875ef5b661251b103e204957b5cccb9fe0c6fa0679c41bc43caadc409c8`.
