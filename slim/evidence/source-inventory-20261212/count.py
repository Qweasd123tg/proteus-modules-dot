import collections
import io
import json
import pathlib
import subprocess
import tarfile

refs = {
    "core": "0aadcacdc81b05a21e12ae604ea06f9e8f7a1f8d",
    "modules": "b8f6191a004db2362daf55e840bc3f1b96382952",
    "desktop": "89abefead52cc763f051b9f246d13bf6fb0e7d12",
    "extensions": "23d8b483da50b028e20515689f833b572808619c",
}
out = {}
for repo, ref in refs.items():
    counter = collections.Counter()
    buckets = collections.defaultdict(collections.Counter)
    with tarfile.open(fileobj=io.BytesIO(subprocess.check_output(["git", "-C", repo, "archive", ref]))) as tree:
        for file in tree:
            if not file.isfile() or not file.name.endswith(".rs"):
                continue
            path = pathlib.PurePosixPath(file.name)
            bucket = ("desktop_vendor" if repo == "desktop" and path.parts[0] == "vendor"
                      else "extension_experiments" if repo == "extensions" and path.parts[0] == "experiments"
                      else "remaining")
            tagged_test = (any(part in ("test", "tests", "bench", "benches") for part in path.parts[:-1])
                           or path.stem == "tests" or path.stem.endswith("_tests"))
            data = tree.extractfile(file).read()
            physical = data.count(b"\n") + int(bool(data) and not data.endswith(b"\n"))
            key = "test_path" if tagged_test else "other_path"
            counter[bucket] += physical
            buckets[bucket][key] += physical
    out[repo] = {"commit": ref, "physical_rust_lines": sum(counter.values()), "buckets": buckets}
print(json.dumps(out, indent=2))
