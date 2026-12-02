# Portable: one base manifest read per retained extension

Base: `Proteus-harness/Proteus-desktop@df3e94ebf7d2e8d5c0c3607d2798ea36af439d03`.

* **Remove:** the standalone preflight wrapper that rediscovered and reopened all base extension manifests when replacing Desktop but retaining extensions.
* **Simplify:** the base package reader already parses each extension manifest to validate executables. Let it compare that same snapshot against the replacement Desktop's protocol and features when requested by the portable CLI. Checks still take place before source resolution/builds, and completeness errors still come first.
* **Keep:** a separate check of the assembled stage before publish, the intentionally repairable base when replacing both Desktop and Extensions, the selected Extensions source validation and its legacy fallback, all package/runtime contracts and the update lock. No changes to publication or the shipped package format.

Apply in the Desktop checkout: `git am /path/to/desktop.patch`.

Verified with `python3 -m unittest discover -s scripts -p 'test*.py'`: 190 passed, including real CLI staging on synthetic package data and local Cargo fixtures. The new main-path regression sees two reads on the stock checkout and one on the candidate. Existing compatibility failure, repair, staged validation and publication tests remain passing. Forward and reverse index checks passed on exact trees. Full native GUI build and release publication were not performed.
