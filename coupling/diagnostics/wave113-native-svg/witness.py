"""Count corpus construction while validating the same finite SVG receipts."""
from argparse import Namespace
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch


def load(version):
    scripts = Path(version).resolve() / "examples/performance/native-svg"
    spec = importlib.util.spec_from_file_location(version, scripts / "run.py")
    runner = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(scripts))
    try:
        spec.loader.exec_module(runner)
    finally:
        sys.path.pop(0)
    return runner


def run(version):
    runner = load(version)
    with TemporaryDirectory() as directory, patch.object(runner, "SvgFixture"), \
         patch.object(runner, "manifest", wraps=runner.manifest) as construct:
        output = Path(directory) / "fixture"
        prepared = runner.prepare(Namespace(output=output))
        stages = json.loads((output / "corpus.json").read_text())["stages"]
        receipts = output / "rendered.jsonl"
        wanted = [{"stage": row["stage"], "svg_sha256": row["svg_sha256"]} for row in stages]
        result = []
        for poll in range(100):
            visible = wanted[:poll % len(wanted) + 1]
            receipts.write_text("".join(json.dumps(item) + "\n" for item in visible) + '{"partial":')
            found = runner.read_receipts(output, *prepared[2:])
            assert found == visible
            result.append(found)
        fingerprint = sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()
        print(version, "polls", len(result), "corpus_builds", construct.call_count,
              "svg_hashes", construct.call_count * len(stages) * 2, "receipt_trace_sha256", fingerprint)
        return construct.call_count, result


before, after = map(run, ("clean", "tree"))
assert before[0] == 101 and after[0] == 1
assert before[1] == after[1]
