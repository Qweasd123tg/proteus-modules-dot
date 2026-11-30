# Context extension: cache the rendered popup root

Apply `extensions.patch` to Proteus-harness/Proteus-desktop-extensions at `0377b7155cca744f9fbf8d0a32c4eae175359140`.

**Before:** Context kept the full /context reply (minus compaction lineage) and rebuilt the widget tree on each repaint, including when its cache hit. Each render handed a fresh owned root to the SDK.

**After:** Context projects /context once on a cache miss, drops the reply and shares the rendered root with the SDK. A mounted popup with the same addressed session and usage reuses that root. New opens and changed usage still fetch, failed fetches still show the SDK's previous-root fallback, and no worker, token or API boundary moves. Other views retain their original paths. The existing cache-key semantics and view protocol stay the same. There is no allocation-size or end-to-end timing claim.

## Verification

Five native Context tests passed. Eight complete view frames matched between separately built stock and patched workers; both sent the same six addressed reads. Scenarios include repaint with unchanged usage, changed usage, close/reopen, a different addressed session, HTTP 503 fallback and recovery. Diagnostics distinguish individual replies, and unused compaction lineage does not reach the view.

Run the standalone witness with `python3 verify-context-popup.py EXT_CHECKOUT STOCK_CONTEXT_BIN PATCHED_CONTEXT_BIN`. It starts a synthetic loopback server, launches both real binaries in temporary directories and compares view frames and read targets. No real session or server is involved.
