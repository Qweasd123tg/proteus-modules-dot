"""File fixtures and observations, no subprocesses or transports."""
from dataclasses import replace
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import matrix as m


def observations(filename, cases):
    records = [json.loads(line) for line in Path(filename).read_text().splitlines()]
    assert [row[0] for row in records] == [c.name for c in cases]
    for _, passes in records:
        assert len(passes) == 2
        for raw, loaded in passes:
            assert isinstance(raw, str)
            m.checked(loaded)
    return dict(records)


def check(c, left, right):
    m.compare(c, left[0], right[0])
    if c.predicts_base_loss:
        keys = list(c.load(c.text)["tools"])
        if "mcp_servers" not in keys:
            keys.append("mcp_servers")
        assert list(c.load(right[0][0])["tools"]) == keys, c.name
    for passes, loss in [(left, c.predicts_base_loss), (right, False)]:
        first, loaded = passes[0]
        again, reread = passes[1]
        assert loaded == reread, c.name
        before, after = m.parse(c.ext, first), m.parse(c.ext, again)
        if loss:
            # Baseline may materialize [] on the second save once its original list was lost.
            m.selected(before, c.path)["tools"]["mcp_servers"] = []
        order = [list(m.selected(doc, c.path)["tools"]) for doc in (before, after)]
        if c.name == "missing/0/fill":
            # Both sides emit identical bytes at each pass. When no root table
            # existed, its header moves behind the first AoT on the second save.
            assert left == right and order == [["enabled", "mcp_servers"], ["mcp_servers", "enabled"]]
        else:
            assert order[0] == order[1], c.name
        m.check_document(replace(c, expected=[]) if loss else c, after, reread)
        assert before == after, c.name
        for marker in ("# keep neighbor", "# keep inline tools", "# keep tools header"):
            if marker in c.text:
                assert marker in again, c.name
    if not c.predicts_base_loss:
        assert left[1] == right[1], c.name


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions are required")
    expected = "caffd1cf8407393c6e15949af5abab0088a4395f82050e6c4a50c411b93fb5ad"
    assert m.preflight()["inputs_sha256"] == expected
    cases = list(m.examples())
    if sys.argv[1:] == ["emit"]:
        rows = [{k: getattr(c, k) for k in ("name", "ext", "text", "path", "operation")} for c in cases]
        print(m.encode([m.checked(m.PRIMARY_ENTRIES), rows]))
    elif len(sys.argv) == 4 and sys.argv[1] == "compare":
        old, new = [observations(p, cases) for p in sys.argv[2:]]
        for c in cases:
            try:
                check(c, old[c.name], new[c.name])
            except Exception as e:
                raise AssertionError(c.name) from e
        print("matched:", len(cases), "first-save differences:", sum(old[k][0] != new[k][0] for k in old))
    else:
        raise SystemExit("emit | compare OLD/observations.jsonl NEW/observations.jsonl")
