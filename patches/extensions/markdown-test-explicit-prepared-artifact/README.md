# Batch35: scoped Markdown native streaming check

Owned change: Extensions `tests/test_markdown_streaming.py` only, base f7aaf9b4d7bcee5db27cb82579c9081d83efbaf9. Default/direct/discovered tests still run `package.py --package markdown-render`, install the ZIP, run the same two distinct native tests. Explicit `--prepared DIRECTORY` probes a caller-extracted Markdown package with identical shipped manifest and regular executable. Reports exact binary path and SHA-256 and explicitly says current source was not built. It is not packaging or release qualification. No tests deleted, build flags changed or CI rules edited. Test cases and protocol/extension source untouched.

One locked offline release build provided the comparison artifact. On seven alternated warmed trials each, pre-change default median 516.03 ms, current default 452.24 ms, prepared 174.42 ms. Current default and former default always invoked Cargo once; prepared never invoked Cargo (PATH command mock would reject it). Do not attribute default timing difference to the patch; default path is unchanged. Extracted artifact bytes matched the Cargo release binary; tested binary SHA-256 `4a6551098a30d0afbab997617f016924cb1719421363cb1e870b4d6867330189`.

Both native tests pass in all modes. Injecting an identical intentionally bad warm widget after actual transport fails the same 10 subcases in all three modes, with no fixture setup errors. Five malformed paths/fixtures (missing location, wrong manifest command, symlinked executable, symlinked bin directory, chmod without execute permission) failed before launch/Cargo; explicit mode also passed both tests under Python 3.13. No external service involved.

Reproduce:
```bash
python3 tests/test_markdown_streaming.py -v
# From the same revision, extract a selected ZIP preserving executable modes first.
python3 tests/test_markdown_streaming.py --prepared /absolute/extracted-package -v
```

Independent baseline issue, **not fixed here**: `python3 -m unittest discover -s tests -p test_content_render_ack.py` collects the CLI-only compatibility suite, but the needed `BINARIES` mapping is populated in __main__ only. Observed 8 KeyError('candidate') and 2 optional-fixture skips (10 collected). Keep every compatibility case; a follow-up should explicitly wire the native SDK example and registered legacy/Markdown binaries into the suite's invocation, not remove or silently skip it.

Применение: git am 0001-markdown-test-explicit-prepared-artifact.patch
База: f7aaf9b4d7bcee5db27cb82579c9081d83efbaf9
Коммит: ea788b3a2ae59130b89336162e7d912ad7ae11ed
Дерево: bbb4685e8eeb485cdaa87502ef376c010758e2be
