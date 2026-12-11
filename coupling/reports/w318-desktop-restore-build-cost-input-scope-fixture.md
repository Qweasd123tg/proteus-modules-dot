## W318 Build — repair the build-cost source-scope regression fixture

Desktop base: 9b15dcc52eb2b99ae7720e26ad57788f4e3c9469. Checked Dot tree 7b24115eb45d7adf2fe934b42c0450622bd533bf: #0582 adds the component/source-scope test; #0670 binds the actual runner to an exact sampler source. Neither repairs the combined fixture. No changes to production code.

Reproduced on copied clean source: 13 discovered tests; test_inputs failed in all three subcases (modules-only, Core+Modules and Desktop-only) **before** it checked the source set. The fixture passed a nonexistent --core-source. Populate the expected path with an empty Python source. Actual sampler selection and hashing remain enabled; the test already stubs the compiler and recorder. The separate missing/shadowed sampler test remains intact.

Before: 1 failing method/3 subcase errors; afterwards all 13 pass, including the 3 scopes and missing/shadowed rejection. Command: from examples/performance/build-cost run `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -v`. Context required for inventory: exact scripts/runtime_paths.py from the same tree. git apply --check against a fresh copy of the pinned test succeeded. This changes neither runtime nor packaging memory or speed. No full release build. Patch SHA-256 a33ee8f92f3544c532d10ccbce37719507843fbcbf0b60101a6e802098d053f1.
