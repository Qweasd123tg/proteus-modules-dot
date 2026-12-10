"""Measure Python allocations for two exact scripts on one generated log."""
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import tracemalloc


def load(version):
    path = Path(version) / "examples/performance/native-history/run.py"
    spec = importlib.util.spec_from_file_location(version, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


with TemporaryDirectory() as directory:
    log = Path(directory) / "synthetic.log"
    with log.open("wb") as output:
        output.write(b'PROTEUS_STARTUP {"stage":"ready","elapsed_ms":3}\n')
        block = b"synthetic background diagnostic without any trace marker\n" * 100
        for index in range(1600):
            output.write(block)
            if index % 100 == 0:
                output.write(b"PROTEUS_HISTORY " + json.dumps({"case": index}).encode() + b"\n")
        output.write(b'PROTEUS_STARTUP {"stage":"ready","elapsed_ms":9}\n')
    outputs = []
    for name in ("clean", "tree"):
        module = load(name)
        tracemalloc.start()
        result = module.traces(log)
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        outputs.append(result)
        print(name, "log_bytes", log.stat().st_size, "python_peak_bytes", peak,
              "stages", len(result[0]), "windows", len(result[1]))
    assert outputs[0] == outputs[1]
