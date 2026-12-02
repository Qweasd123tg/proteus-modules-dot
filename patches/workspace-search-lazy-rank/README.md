# Workspace search: do not fully sort matches that will not be returned

Base: `Proteus-harness/Proteus-core@36a4c34a704ea546112ddc961560f40d2814952d`.

- Remove the global sort of every scored workspace path. Build a heap in place from the same borrowed candidate records, then pop by rank only while filling the response.
- Keep exactly the comparator policy (score, shorter path, lexical order, directories before identical file paths). Missing tracked paths are still skipped in ranked order and can be replaced by lower-ranked live results. The result limit is still checked before probing any extra path for existence.
- Keep Git discovery, ignore rules, workspace routing, authorization, path ownership, response fields and candidate limits. This changes ordering work only, not path scoring. An exhausted heap can still require popping all candidates, and no whole-app latency or memory gain is claimed.

Apply in the Core checkout with `git am /path/to/core.patch`.

Verified with the repository runner: 825 native Core tests passed, 3 ignored, using separately built reference and storage workers from Modules main `00a2d208`. The Git fixtures cover deleted results below and above the 200-row cap, an identical directory/file tie, ignore rules and more than 200 stale high-ranked paths. Exact forward/reverse index checks passed.
