import hashlib
import importlib.util
import json
from pathlib import Path
import runpy
import statistics
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import tracemalloc

here = Path(__file__).resolve().parent
scripts = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(scripts))
names = ("split_base", "split_candidate")
modules = {}
for name in names:
    spec = importlib.util.spec_from_file_location(name, scripts / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    modules[name] = module
# Reuse fixture definitions without running instrumented controls.
probe = (here / "probe.py").read_text().split("\nrecords = ", 1)[0]
fixture = {}
exec(compile(probe, "probe-fixture-definitions", "exec"), fixture)
def run(archive, root, implementation):
    with TemporaryDirectory(dir=root, prefix="output-") as work:
        output = Path(work)
        started = time.perf_counter_ns(), time.process_time_ns()
        implementation.split_release(archive, output, fixture["VERSION"])
        done = time.perf_counter_ns(), time.process_time_ns()
        result = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in output.iterdir()}
        return [(b - a)/1e6 for a,b in zip(started, done)], result
with TemporaryDirectory(prefix="split fixture timing ") as temporary:
    root = Path(temporary)
    archive = root / "Proteus.tar.gz"
    fixture["create_archive"](archive, fixture["bundle_fixture"]())
    _, expected = run(archive, root, modules[names[0]])
    _, warm = run(archive, root, modules[names[1]])
    assert warm == expected
    data = {n: [] for n in names}
    for index in range(6):
        for name in (names if index % 2 == 0 else reversed(names)):
            row, result = run(archive, root, modules[name])
            assert result == expected
            data[name].append(row)
    peaks = {n: [] for n in names}
    for index in range(4):
        for name in (names if index % 2 == 0 else reversed(names)):
            with TemporaryDirectory(dir=root, prefix="mem-") as work:
                tracemalloc.start()
                modules[name].split_release(archive, Path(work), fixture["VERSION"])
                peaks[name].append(tracemalloc.get_traced_memory()[1])
                tracemalloc.stop()
    result = {n: {"runs_wall_cpu_ms": data[n], "median_wall_cpu_ms": list(map(statistics.median,zip(*data[n]))),
                  "sampled_peak_bytes": peaks[n]} for n in names}
    result["input_sha256"] = hashlib.sha256(archive.read_bytes()).hexdigest()
    result["input_compressed_bytes"] = archive.stat().st_size
    print(json.dumps(result, indent=2, sort_keys=True))
