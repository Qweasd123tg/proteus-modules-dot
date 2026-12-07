#!/usr/bin/env python3
"""Private synthetic v8 hook: record AfterTool arrival; block until release or EOF."""
import json
import select
import sys
import time
from pathlib import Path

marker, release = map(Path, sys.argv[1:])
for line in sys.stdin:
    req = json.loads(line)
    if "id" not in req:
        continue
    if req["method"] == "initialize":
        answer = dict(protocol_version="v3", component_id="effect-gate",
                      exports=[dict(slot="hook", module_id="effect-gate",
                                    contract_version="v8", composition="ordered_many",
                                    module_features=[], config_schema=None)])
    else:
        event = req["params"]["params"]["event"]
        if event["event"] == "after_tool":
            assert event["call"]["name"] == "apply_patch"
            with marker.open("x") as out:
                json.dump(dict(call_id=event["call"]["id"]), out)
            deadline = time.monotonic() + 25
            while not release.exists():
                if time.monotonic() >= deadline:
                    raise TimeoutError("fixture gate was not released")
                poll = select.poll()
                poll.register(sys.stdin.fileno(), select.POLLHUP | select.POLLERR)
                if poll.poll(20):
                    sys.exit(0)
        answer = {"result": {"action": "continue"}}
    print(json.dumps(dict(jsonrpc="2.0", id=req["id"], result=answer)), flush=True)
