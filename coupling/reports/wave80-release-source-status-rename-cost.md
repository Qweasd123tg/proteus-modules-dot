# Wave 80 — avoid unused rename matching during release source checks

Exact Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`; Dot reference `e0b0221b43c6628e2c1540904cb36e9f05da0658`.
Patch `desktop-skip-unused-rename-detection-in-release-source-status.patch`, SHA-256 `c768ea66d9df2037b11f16e4877adc3b6668f5cde6c20e829181ff4d0df770e6`, Git blob `d0846c201ef1acfed0d66069da775dd9cb87f8e8`.

The release gate and provenance builder call `release_metadata.worktree_status`; both consume only the current commit and a dirty Boolean, never the changed path classification or similarity score. Add Git's documented [`--no-renames`](https://git-scm.com/docs/git-status) to suppress only that classification. Deleted and added paths still make the checkout dirty; all worktree, untracked and pinned-revision checks remain. Neither source-status read was removed, no trust/lock change, no tar extraction/filter/archive change.

## Measured dirty rejection work

Real Git 2.47.3, one local synthetic Git repo, 420 tracked 6 KiB text files renamed to new basenames and given one appended line each, with the moved files staged. In five alternating warm observations per option, the same status check dropped from median **217.85 ms** (198.59–223.59) to **3.73 ms** (3.41–4.56). Git trace shows one `inexact renames` region before, zero after. Both agreed on HEAD and dirty. Correctly, the latter emits separate deletion/add records instead of 420 rename records; this increases the captured stdout in this dirty case from 65,595 to 111,375 bytes. The clean fixture produced identical 75-byte status and the same decision; no clean-build, archive-generation, whole-release or application-performance improvement is claimed. This removes a known cost on rejection of a mass-rename dirty source.

## Scope and results

- Old and new exact Python `worktree_status` agreed in 14 actual Git states, including clean, ignored, untracked, staged/unstaged content edits, unstaged rename, staged case-only rename, deletion, unborn and detached, and the 420-file staged move. The 20 stock tests in `test_release_source_record` and `test_release.ReleaseSourcesTests` passed (exact source pins, dirty refusal, local committed source archive fixtures among them).
- Strict exact apply/reverse on the 25-file thin Desktop checkout and after published #0319–#0324. Candidate tree `2fe507970027684ce58633b5d899ed893e89a251`; layered candidate `9980cbc61d4fc8d952a198697f84ff084ae00fa2`. All reverse trees restored, no diagnostics. 361 exact ready/candidate/docs patch headers checked, none touches `release_metadata.py` or its stock status test.
- Artifacts `git-status-batch.json`, `status-parity.json` and `source-stock.log` accompany this report. No full aggregate retest, Cargo, product build, remote CI or publication.
