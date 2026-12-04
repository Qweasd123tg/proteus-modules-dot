# Pass Git fixture identity at commit time, like Core

Desktop's read-only build-commit gate uses the same command-local identity
and no-signing arguments as the already-synchronized Core fixture. No test
removed, no global Git config read/written; each initialized local test repo
no longer needs three persistent config writes and three Git subprocesses.

Ran the exact six tests before and after against Git 2.56.1 with offline Cargo,
including loose/packed refs, detached HEAD, linked worktrees and reftable.
All six test method ASTs identical. In 24 fixed-date interleaved pairs for files
and 24 for reftable, both initial and advanced commit objects and SHAs identical.
Initialization 6→3 Git calls; 15 fewer across full native suite. Isolated
setup medians files 17.01→10.84 ms, reftable 16.98→11.46 ms. Entire suite one
run 3.36 versus 3.43s; no total speed claim. Production build.rs unchanged.

Применение: git am 0001-desktop-build-commit-fixture-identity.patch
База: afe983453c216e8da50f6e935be5c788995b8ee4
Коммит: 1447a9ae290bfa89761bd1b150c03cd130e33fee
Дерево: 28dacdabc4c333bb07b2ed4c5fa0d75b4a4f6a70
Компонент комплекта: desktop
