from pathlib import Path
import hashlib
import json
import os
import sys
import unittest

root = Path(sys.argv[1]).resolve()
output = Path(sys.argv[2])
mode = sys.argv[3]
files = ("test_check_licenses", "test_release_proxy", "test_release_runtime_paths",
         "test_release_portable_compatibility")
if mode == "flat":
    sys.path.insert(0, str(root / "scripts"))
    modules = files
elif mode == "reverse":
    sys.path.insert(0, str(root / "scripts"))
    modules = files[::-1]
elif mode == "qualified":
    sys.path.insert(0, str(root))
    modules = tuple("scripts." + module for module in files[:2])
else:
    raise ValueError(mode)
subjects = {"check_licenses.py", "system_proxy.py", "run.py", "runtime_paths.py",
            "release_metadata.py", "portable.py", "portable_state.py"}
observed = []
seen = set()
keep_alive = []
def observe(frame, event, value):
    if event != "call" or frame.f_code.co_name != "<module>":
        return
    path = Path(frame.f_code.co_filename)
    if path.name not in subjects or not path.is_relative_to(root / "scripts"):
        return
    namespace = frame.f_globals
    spec = namespace["__spec__"]
    registered = sys.modules.get(spec.name)
    assert path == Path(spec.origin) == Path(namespace["__file__"])
    # One correct source can be used repeatedly; it must never share module state.
    assert id(namespace) not in seen
    keep_alive.append(namespace)
    seen.add(id(namespace))
    observed.append([spec.name, path.relative_to(root).as_posix(),
                     str(registered is not None and vars(registered) is namespace),
                     namespace["__package__"], spec.loader.name])

sys.setprofile(observe)
try:
    suite = unittest.defaultTestLoader.loadTestsFromNames(modules)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
finally:
    sys.setprofile(None)
known = mode == "qualified" and os.environ.get("ARCH175_LAYER") == "series"
if known:
    # #0798's absolute recorded_text_reads import already fails from this entry.
    # Check that exact error without declaring this archived pre-existing issue green.
    assert result.testsRun == 7 and len(result.errors) == 1 and not result.failures
    [(case, error)] = result.errors
    assert case.id().endswith(".test_check_licenses")
    assert error.rstrip().endswith("ModuleNotFoundError: No module named '_fixture_source'")
    assert "from _fixture_source import recorded_text_reads" in error
else:
    assert result.wasSuccessful()
for name, path, registration, _, _ in observed:
    if name in ("check_licenses","system_proxy","run"):
        assert registration == "False"
    if name.startswith(("_compatibility","_serialization")):
        assert registration == "True"
for name in ("check_licenses","system_proxy","run","_compatibility_metadata","_compatibility_paths"):
    if mode!="qualified" or name in ("check_licenses","system_proxy"):
        assert any(row[0]==name for row in observed) == (not known or name != "check_licenses")
if mode != "qualified":
    assert all(name not in sys.modules for name in ("check_licenses","system_proxy","run","_compatibility_metadata","_compatibility_paths"))
data = (json.dumps(observed, ensure_ascii=False, separators=(",", ":"))+"\n").encode()
output.write_bytes(data)
print("tests",result.testsRun,"skips",len(result.skipped),"loads",len(observed),"known_qualified_errors",int(known),
      "sha256",hashlib.sha256(data).hexdigest(), flush=True)
