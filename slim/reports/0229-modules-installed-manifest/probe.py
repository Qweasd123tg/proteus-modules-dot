"""Run beside an isolated copy of Modules under ./src, offline with Python 3.11+."""
import hashlib
import importlib.util
import json
import os
import sys
import tempfile
import zipfile
from collections import Counter
from pathlib import Path

here = Path(__file__).resolve().parent
src = here / "src"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, src / path)
    obj = importlib.util.module_from_spec(spec)
    sys.modules[name] = obj
    spec.loader.exec_module(obj)
    return obj


pack = load("package62", "package.py")
standalone = load("optional62", "workflow/opencode-runtime/install.py")
packages = pack.packages()
assert len(packages) == 22
stock = src / "workflow/opencode-runtime"
stock_presets = json.loads((stock / "model-connections.json").read_text())
tests = []
counts = Counter()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode()


def expect_rejection(run, kind, message):
    try:
        run()
    except (ValueError, OSError, KeyError, SystemExit) as err:
        assert type(err) == kind, err
        text = str(err).replace(str(scratch), "<tmp>")
        assert message in text, text
        return [kind.__name__, text]
    raise AssertionError("unexpected acceptance")


def log(group, *row):
    counts[group] += 1
    tests.append([group, *row])


for data in (b"", b"ordinary worker\n", "Команда \u2028ラ\0".encode(), bytes(range(256)) * 1025):
    with tempfile.TemporaryDirectory(prefix="modules policy ", dir=here) as tmp:
        scratch = Path(tmp)
        runtime = scratch / "ready"
        artifact = scratch / "mock worker"
        artifact.write_bytes(data)
        artifact.chmod(0o755)
        digest = sha(data)
        assert pack.file_sha256(artifact) == digest
        for name, item in packages.items():
            record = pack.artifact_record(item, artifact)
            assert record["sha256"] == digest and record["version"] == item.version
            pack.install(item, artifact, runtime, expected_sha256=digest)
            namepath = f"share/modules/{name}/module.json"
            path = runtime / namepath
            raw = path.read_bytes()
            expected = {"id": name, "version": item.version, "command": [f"bin/{item.binary}"],
                        "exports": item.exports, "sha256": digest}
            if item.model_connections:
                expected["model_connections"] = item.model_connections
            assert raw == canonical(expected)
            assert (runtime / expected["command"][0]).read_bytes() == data
            log("install", name, digest, sha(raw), path.stat().st_mode)
            archive = pack.archive(item, artifact, scratch / "zip", expected_sha256=digest)
            with zipfile.ZipFile(archive) as inp:
                assert inp.read(namepath) == raw
                assert inp.read(expected["command"][0]) == data
            log("zip", name, digest, sha(archive.read_bytes()))
            archive.unlink()
            invalid = "0" * 64
            failed = expect_rejection(lambda: pack.install(item, artifact, runtime, expected_sha256=invalid),
                                      SystemExit, "artifact changed before publication")
            assert path.read_bytes() == raw
            log("changed", name, digest, failed)
            (runtime / expected["command"][0]).unlink()
        app = scratch / "standalone"
        launcher = app / "bin/proteus-opencode-module"
        launcher.parent.mkdir(parents=True)
        launcher.write_bytes(data)
        stock_doc = standalone.write_module_manifest(app)
        assert stock_doc == app / "share/modules/opencode-runtime/module.json"
        expected = {"id": "opencode-runtime", "version": json.loads((stock / "package.json").read_text())["version"],
                    "command": ["bin/proteus-opencode-module"],
                    "exports": json.loads((stock / "module-exports.json").read_text()),
                    "sha256": digest, "model_connections": stock_presets}
        assert stock_doc.read_bytes() == canonical(expected)
        log("opencode-stock", digest, sha(stock_doc.read_bytes()), stock_doc.stat().st_mode)

        detached = scratch / "external preset"
        detached.mkdir()
        version = detached / "package.json"
        exports = detached / "module-exports.json"
        presets = detached / "model-connections.json"
        preset = {"id": "custom", "module_id": "пример", "title": "Сборка 👋", "description": "x\n\u2028",
                  "env_allowlist": [], "module_config": {}}
        version.write_bytes(canonical({"version": "beta\u2028К"}))
        exports.write_bytes(canonical({"model": ["пример"]}))
        for choices in (None, [], [preset]):
            if choices is not None:
                presets.write_bytes(canonical(choices))
            previous = standalone.write_module_manifest(app, detached)
            assert previous == stock_doc
            assert previous.read_bytes() == canonical({
                **expected, "version": "beta\u2028К", "exports": {"model": ["пример"]},
                "model_connections": [] if choices is None else choices,
            })
            log("opencode-detached", digest, sha(previous.read_bytes()), previous.stat().st_mode)

        accepted = stock_doc.read_bytes()
        def refusal(kind, needle):
            err = expect_rejection(lambda: standalone.write_module_manifest(app, detached), kind, needle)
            assert stock_doc.read_bytes() == accepted
            log("opencode-reject", digest, err)

        for bad, error in (([preset, preset], "Invalid model connection preset"),
                           ([dict(preset, module_id="wrong")], "not exported"),
                           ({"not": "a list"}, "Invalid model connection presets")):
            presets.write_bytes(canonical(bad))
            refusal(ValueError, error)
        presets.write_bytes(b"{")
        refusal(json.JSONDecodeError, "Expecting")
        launcher.unlink()
        refusal(FileNotFoundError, "proteus-opencode-module")
        version.write_bytes(b"{}")
        refusal(KeyError, "version")
        version.unlink()
        refusal(FileNotFoundError, "package.json")
        exports.unlink()
        refusal(FileNotFoundError, "module-exports.json")

encoded = canonical(tests)
print(json.dumps({"rows": len(tests), "groups": dict(counts), "bytes": len(encoded), "sha256": sha(encoded)}))
if len(sys.argv) == 2:
    (here / sys.argv[1]).write_bytes(encoded)
