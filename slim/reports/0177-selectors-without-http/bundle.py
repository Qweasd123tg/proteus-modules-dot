from pathlib import Path
import os, tempfile, json, hashlib, subprocess as sp, zipfile, sys, shutil
from collections import Counter
W = Path(__file__).parent
label = sys.argv[1]
sys.path.insert(0, str(Path.cwd()))
import package
calls = []
original = package.built_binaries
def trace(packages, cmd):
    names = [p.name for p in packages]
    assert [cmd[i+1] for i, a in enumerate(cmd) if a == "-p"] == ["extension-" + k for k in names]
    print('group', names, 'free_MiB', shutil.disk_usage(W).free >> 20, flush=True)
    output = sp.check_output(["cargo", "tree", "--offline", "--locked", "-e", "features"] + cmd[cmd.index("-p"):], text=True)
    (W / (label + "-group-" + str(len(calls)) + ".tree")).write_text(output)
    assert ('ureq v' in output) == (len(calls) == 0)
    assert ('proteus-extension feature "http-api"' in output) == (len(calls) == 0)
    calls.append(names)
    return original(packages, cmd)
package.built_binaries = trace
with tempfile.TemporaryDirectory(dir=W / "temp") as tmp:
    path = Path(tmp) / "bundle"
    sys.argv = ["package.py", "--bundle", str(path)]
    package.main()
    assert len(calls) == 2 and len(set(sum(calls, []))) == 13
    assert sorted(sum(calls, [])) == sorted(p.name for p in path.iterdir())
    assert list(map(len,calls)) == ([9,4] if label == "old" else [7,6])
    payload = {}
    for p in sorted(path.iterdir()):
        exe = p / "bin" / p.name
        data = exe.read_bytes()
        payload[p.name] = {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        if p.name in ("mode","model"):
            print(p.name, payload[p.name], flush=True)
            with zipfile.ZipFile(W / (label + "-zip") / (p.name + ".zip")) as z:
                assert z.read("extension.json") == (p / "extension.json").read_bytes()
                assert z.read("bin/" + p.name) == data
    (W / (label + "-bundle.json")).write_text(json.dumps(payload, indent=2))
    print("bundle bytes", sum(p['size'] for p in payload.values()), "free_MiB", shutil.disk_usage(W).free >> 20, flush=True)
    result = sp.run([sys.executable, "tests/wire.py", "--packages", str(path)], timeout=90, check=True)
