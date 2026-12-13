"""Exact refusal oracle for ARCH44, independent from the roundtrip comparator."""
from collections import Counter
from pathlib import Path
from sys import argv
import json
import matrix as m

if not __debug__:
    raise SystemExit("assertions are required")
missing = 'inline agent role "absent" was not found'
toml_missing = 'agent_control.roles must be an array'
metadata = 'addon settings cannot be represented as TOML'
cases = list(m.examples())
assert len(cases) == 96
gold = [[c.name, missing, toml_missing if c.ext == "toml" else missing,
         metadata if c.ext == "toml" and c.operation == "unchanged" else None] for c in cases]
for filename in argv[1:]:
    actual = [json.loads(row) for row in Path(filename).read_text().splitlines()]
    assert len(actual) == len(gold), filename
    for entry, expected in zip(actual, gold):
        assert entry == expected, (entry, expected)
    print(filename, "read", Counter(x[1] for x in actual), "write", Counter(x[2] for x in actual),
          "metadata", Counter(x[3] for x in actual if x[3]))
