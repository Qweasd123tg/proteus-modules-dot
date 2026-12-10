"""Compare check-copy receipts with a locally generated finite capture."""
from contextlib import redirect_stdout
import importlib.util
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import tracemalloc
from types import SimpleNamespace


def load(version):
    scripts = Path(version).resolve() / "examples/performance/native-stream"
    spec = importlib.util.spec_from_file_location(version, scripts / "run.py")
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(scripts))
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.pop(0)
    return module


with TemporaryDirectory() as directory:
    output = Path(directory)
    (output / "state.json").write_text('{"stage":"barrier","status":"running"}')
    path = output / "clip"
    receipt_path = output / "copy-barrier-primary.json"
    args = SimpleNamespace(output=output, stage="barrier", row="primary", file=path)
    old, new = (load(version) for version in ("clean", "tree"))
    expected = old.EXPECTED["barrier"]["primary"].encode()
    for case in ("exact", "unexpected_large"):
        with path.open("wb") as capture:
            capture.write(expected)
            if case == "unexpected_large":
                block = b"x" * 65536
                for _ in range(256):
                    capture.write(block)
        receipts = []
        for module in (old, new):
            error = None
            with redirect_stdout(io.StringIO()):
                tracemalloc.start()
                try:
                    module.check_copy(args)
                except RuntimeError as exc:
                    error = str(exc)
                finally:
                    _, peak = tracemalloc.get_traced_memory()
                    tracemalloc.stop()
            receipt = json.loads(receipt_path.read_text())
            del receipt["at_ns"]
            print(case, module.__name__, "actual_bytes", receipt["actual_bytes"],
                  "python_peak_bytes", peak)
            receipts.append((receipt, error))
        assert receipts[0] == receipts[1], case
