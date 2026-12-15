#!/usr/bin/env python3
"""Probe the optional retry notice in a real Context worker; only loopback mock I/O."""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
import time

support, *executables = sys.argv[1:]
spec = importlib.util.spec_from_file_location("mock_context", support)
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)

def suite(exe):
    with fixture.case(exe) as (p, server):
        p.hint(24, new=True)
        p.render()
        p.loading()
        first = server.expect(fixture.COMPACT)
        first.answer({"error":"unsupported compact"}, 404)
        server.expect(fixture.FULL).answer({"error":"first report unavailable"}, 503)
        failure = p.refusal("first report unavailable")
        since = time.monotonic()
        p.render("peer")
        assert p.refusal("first report unavailable", "peer")["root"] == failure["root"]
        server.no_request(.30)
        same_route = server.expect(fixture.FULL, timeout=7)
        elapsed = time.monotonic() - since
        assert 4.3 <= elapsed <= 6.9, elapsed
        p.loading()
        p.render("peer")
        p.loading("peer")
        # While the SDK owns a deferred retry, the old notice/deadline is retired.
        server.no_request(.45)
        same_route.answer({"error":"second report unavailable"}, 503)
        failure2 = p.refusal("second report unavailable")
        p.render("peer")
        assert p.refusal("second report unavailable", "peer")["root"] == failure2["root"]
        server.no_request(.20)
        p.send("close", view="peer")
        # A manual refresh abandons the failed read; a fresh hint starts with its
        # own compact route, not the old fallback or its outstanding backoff.
        p.refresh()
        reset = server.expect(fixture.COMPACT)
        p.loading()
        reset.answer(fixture.reading(27))
        p.loaded(27)
        server.no_request(.12)
        frames = b"".join(p.frames)
        return p.incoming, len(p.frames), len(server.record), len(frames), sha256(frames).hexdigest(), server.record

outcomes = [suite(str(Path(exe).resolve())) for exe in executables]
for result in outcomes:
    print(json.dumps(result, ensure_ascii=False, separators=(",",":")))
assert all(result == outcomes[0] for result in outcomes)
