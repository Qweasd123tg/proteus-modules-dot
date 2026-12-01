# Context Pack: move the task text into the first chunk

Base Modules `0debbc8c8fdaee35da3306ce23794675bbb316d5`.

Simple and Repo Aware previously copied the input text into their first
output chunk before provider callbacks. They now keep that position reserved,
then move the input text into it after retrieval and before budget admission
or token estimation. Providers still receive the original task. The output
order, score, metadata, byte limits, and callback behavior are unchanged.
Codex Context does not produce this task chunk and is unchanged.

Apply with `git apply --check modules.patch` then `git apply modules.patch`.
The patch composes with #1148 in either order with `git apply --3way`;
the combined native tests also include #1146.

Native suite: `python scripts/test.py -p context-pack -p proteus-module-runtime`.
The fixture confirms that both builders return the original 192 KiB text
allocation. In Repo Aware, the task beats a tied provider chunk when only one
can fit. Independent before/after workers were built with separate target
directories and `python package.py --package context-pack --profile dev --output DIR`.
The #1148 retrieval fixture and `timeout 25 python verify-tied-budget.py
OLD_WORKER NEW_WORKER` compare raw protocol frames. No app PSS or latency
measurement; packaged comparison is standalone only.
