"""Check a real package.py --bundle output against synthetic API fixtures.

python3 -B verify-wire.py PATCHED_EXTENSIONS DESKTOP BUNDLE
"""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

extension, desktop, bundle = [Path(s).resolve() for s in sys.argv[1:]]
spec = importlib.util.spec_from_file_location("runtime_paths", desktop/"scripts/runtime_paths.py")
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)
launcher.require_extensions(bundle, hint="rebuild extension bundle", native=desktop, bundled=True)
compat = launcher.desktop_compatibility(desktop)
supplied = json.dumps({"protocol": compat["desktop_protocol"], "features": compat["desktop_features"]})
manifests = sorted(bundle.glob("*/extension.json"))
assert len(manifests) == len(list((extension/"packages").glob("*/extension.json")))
for manifest in manifests:
    source = extension/"packages"/manifest.parent.name
    assert manifest.read_bytes() == (source/"extension.json").read_bytes()
    assert not (manifest.parent/"src").exists()
    assert not (manifest.parent/"Cargo.toml").exists()
print("Desktop launch preflight OK for",len(manifests),"packages; Desktop protocol",
      compat["desktop_protocol"],"advertised features",len(compat["desktop_features"]),flush=True)
for name, hello in [("standalone", None), ("desktop", supplied)]:
    env = os.environ.copy()
    env.pop("PROTEUS_TEST_EXTENSION_HELLO",None)
    if hello:
        env["PROTEUS_TEST_EXTENSION_HELLO"] = hello
    print(name,flush=True)
    subprocess.run([sys.executable, "-B", extension/"tests/wire.py", "--packages", bundle],
                   cwd=extension, check=True, env=env, timeout=90)
