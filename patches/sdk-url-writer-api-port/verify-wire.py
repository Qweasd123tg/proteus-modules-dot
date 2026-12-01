"""Use the repository's real extension wire suite and capture HTTP request targets."""
import hashlib
import json
from pathlib import Path
import sys

root, before, after = (Path(arg).resolve() for arg in sys.argv[1:])
sys.path.insert(0, str(root / "tests"))
import wire

targets = []
get = wire.Api.do_GET


def capture(self):
    targets.append(self.path)
    return get(self)


wire.Api.do_GET = capture
responses = []
requests = []
for packages in [before, after]:
    targets.clear()
    for log in (wire.READS, wire.ROOT_LISTS, wire.TOOL_QUERIES, wire.WRITES):
        log.clear()
    responses.append(wire.exercise(packages))
    requests.append(tuple(targets))
assert requests[0] == requests[1], requests
assert responses[0] == responses[1]
print("HTTP-GET-targets", len(requests[1]), "extension-messages", len(responses[1]))
for data in [requests[1], responses[1]]:
    print(hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True).encode()).hexdigest())
