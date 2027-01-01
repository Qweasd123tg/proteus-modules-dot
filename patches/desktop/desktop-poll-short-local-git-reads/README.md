# Detect completion of fast local Git reads sooner

Desktop base 80b2900c514c694345208111067547eba3a7893a. Only local cat-file and recursive ls-tree reads in the catalog fetch/export helper get short initial polls: up to 4 ms at a time in the first 40 ms, then the same 40 ms cadence. Fetch, clone, checkout, revision resolution and other commands retain their normal cadence. Same child/group, environment, timeout/kill/wait, exit checks and published data. No background worker, new library, or change to the set of Git commands.

Narrow native before/after proof using the already-verified #1649 warm export path: actual selected Git routines and actual local file:// partial clone. Four existing export tests pass in each variant. Six paired cold exports and 18 paired warm exports, duplicate object IDs, symlink, executable mode all checked, and Git command counts unchanged. Warm fixture median about 164→19 ms, cold about 246→65 ms. Earlier exact-repository direct Git timing experiment also reduced wait time with no byte/status change; it showed more short polls, bounded to first 40 ms. This is source export, not full application startup or a release build.

Применение: git am 0001-desktop-poll-short-local-git-reads.patch
База: 80b2900c514c694345208111067547eba3a7893a
Коммит: 6545d2514faf91b9894cd40faa57995139b7c71e
Дерево: b0d1082e861c70ad6d80bb57e632aebea1a3da7c
