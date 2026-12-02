"""Compare inert Context popup replies using standard source-tree wire fixtures.

Usage: python3 verify-context.py EXTENSIONS_CHECKOUT PACKAGE_ROOT
Run in a fresh interpreter for each build and compare stdout with cmp.
"""
import http.server
import json
from pathlib import Path
import sys
import threading

checkout, root = map(lambda s: Path(s).resolve(), sys.argv[1:])
sys.path.insert(0, str(checkout / "tests"))
import wire

case = {
    "history_only": {"history":{"estimated_tokens": 6000}},
    "mixed": {"history":{"estimated_tokens": 99}, "latest_usage":{
        "estimated_input_tokens": 400, "max_input_tokens": 800,
        "compaction_trigger_tokens": 600,
        "categories":[{"name": n, "tokens": v} for n,v in [
            ("provider_cache_read", 500), ("messages", 100), ("tiny_bucket", 0.01),
            ("custom_equal_one", 100), ("custom_equal_two", 100),
            ("ignored", 0), ("invalid", "100")]],
    }},
    "actual": {"latest_usage":{"estimated_input_tokens": 14,
        "max_input_tokens": 1000, "actual":{"input_tokens": 1010,
        "cached_input_tokens": 910, "cache_creation_input_tokens": 1}}},
    "empty": {"latest_usage":{"estimated_input_tokens": 123,
        "actual":{},"max_input_tokens":0}},
}
with http.server.ThreadingHTTPServer(("127.0.0.1",0),wire.Api) as server:
    thread=threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    try:
        for name, snapshot in case.items():
            wire.context = lambda: snapshot
            process=wire.Process(root/"context",f"http://127.0.0.1:{server.server_port}")
            offset=len(wire.READS)
            try:
                process.render("popup")
                assert wire.READS[offset:]==[("/context", "/session")], wire.READS[offset:]
            finally:
                process.close()
            for frame in process.wire:
                print(json.dumps([name,frame],ensure_ascii=False))
    finally:
        server.shutdown()
