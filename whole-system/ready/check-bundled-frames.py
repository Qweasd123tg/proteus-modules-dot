"""Compare frames from the combined release bundle to the supplied SDK baseline.

python3 -B check-bundled-frames.py BUNDLE WORKER-FRAMES.PY VERIFICATION.JSON
"""
from pathlib import Path
import os, json, subprocess, sys, tempfile
bundle, fixture, receipt = (Path(s).resolve() for s in sys.argv[1:])
expected = json.loads(receipt.read_text())["frames_each_of_three_runs"]
with tempfile.TemporaryDirectory() as directory:
    base = Path(directory)
    for name, record in expected.items():
        path = base / f"{name}.json"
        process = subprocess.run(
            [sys.executable, "-B", fixture, bundle/name/"bin"/name, path, name],
            check=True, env=dict(os.environ,XDG_CONFIG_HOME=directory), cwd=base,
            capture_output=True, text=True, timeout=40)
        actual = json.loads(path.read_text())
        assert actual == record, (name,actual,record)
        print(name, actual["frames"], actual["bytes"], actual["sha256"])
    print("three repeats; per pass", sum(x["inputs"] for x in expected.values()),"inputs,",
          sum(x["frames"] for x in expected.values()),"frames,",
          sum(x["bytes"] for x in expected.values()),"bytes")
