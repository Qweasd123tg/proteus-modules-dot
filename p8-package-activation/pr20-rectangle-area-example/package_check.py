#!/usr/bin/env python3
"""Build no code: stage a sample module.json, then test its exact native worker."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ID = "rectangle-area"
VERSION = "0.1.0"
MODULE = "example.geometry"
TOOL = "rectangle_area"
COMMAND = "bin/proteus-rectangle-area"
MANIFEST = f"share/modules/{ID}/module.json"
EXPORTS = {"tool": [MODULE]}


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def executable(path):
    return path.is_file() and os.access(path, os.X_OK)


def validate(package):
    """Validate only this authored sample shape, not all Proteus modules."""
    package = package.resolve(strict=True)
    manifest_path = package / MANIFEST
    need(manifest_path.resolve(strict=True) == manifest_path, "linked manifest")
    manifest = json.loads(manifest_path.read_text())
    need(set(manifest) == {"id", "version", "command", "exports", "sha256"}, "manifest shape differs")
    need(manifest["id"] == ID and manifest["version"] == VERSION, "wrong package identity/version")
    need(manifest["command"] == [COMMAND] and manifest["exports"] == EXPORTS, "wrong command or export")
    worker = package / COMMAND
    need(worker.resolve(strict=True) == worker and executable(worker), "worker not a local executable")
    need(digest(worker) == manifest["sha256"], "manifest/worker SHA-256 mismatch")
    return manifest, worker


def stage(worker, package):
    worker = worker.resolve(strict=True)
    need(executable(worker), "worker is not executable")
    package.mkdir(exist_ok=False)
    (package / COMMAND).parent.mkdir()
    shutil.copy2(worker, package / COMMAND)
    manifest = {
        "id": ID, "version": VERSION, "command": [COMMAND],
        "exports": EXPORTS, "sha256": digest(worker),
    }
    (package / MANIFEST).parent.mkdir(parents=True)
    (package / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n")
    validate(package)


def native_probe(validator, worker, cwd, method, params, *, invalid=False):
    exports = {"slot": "tool", "module_id": MODULE, "contract_version": "v7", "module_config": {}}
    result = subprocess.run([
        str(validator), "--component-id", ID, "--export", json.dumps(exports),
        "--cwd", str(cwd), "--timeout-ms", "5000",
        "--probe-export", f"tool/{MODULE}", "--probe-method", method,
        "--probe-params", json.dumps(params), "--", str(worker),
    ], capture_output=True, text=True, timeout=12)
    if invalid:
        need(result.returncode != 0 and "conformance probe returned a module error" in result.stderr
             and "arguments violate schema" in result.stderr, f"wrong rejection: {result.stderr}")
        return
    need(result.returncode == 0, result.stderr)
    report = json.loads(result.stdout)
    need(report["handshake"] == "success" and report["protocol_version"] == "v3", "wrong handshake")
    need(report["component_id"] == ID and report["probe"]["terminal"] == "success", "wrong terminal")
    return report["probe"]["result"]["result"]


def detached_call(cwd, args):
    return {
        "call": {"id": "rectangle-smoke", "name": TOOL, "args": args,
                 "surface": "function", "raw_arguments": None},
        "cwd": str(cwd),
        "attribution": {"execution_id": "00000000-0000-4000-8000-000000000001", "agent": None},
        "skills": {"disabled": [], "packages": []},
    }


def verify(package, validator):
    manifest, worker = validate(package)
    validator = validator.resolve(strict=True)
    need(executable(validator), "conformance program is not executable")
    with tempfile.TemporaryDirectory(prefix="proteus-rectangle-area-") as temp:
        cwd = Path(temp)
        tools = native_probe(validator, worker, cwd, "list", None)
        need(len(tools) == 1 and tools[0]["spec"]["name"] == TOOL
             and tools[0]["spec"]["safety"] == "ReadOnly", f"wrong tool definition: {tools}")
        valid = [(3, 7, 21), (10_000, 10_000, 100_000_000), (3.0, 7, 21)]
        invalid = [(-1, 7), (10_001, 7), (3.5, 7), ("3", 7)]
        for width, height, area in valid:
            call = detached_call(cwd, {"width_mm": width, "height_mm": height})
            response = native_probe(validator, worker, cwd, "invoke", call)
            need(response["ok"] is True and response["call_id"] == call["call"]["id"]
                 and json.loads(response["output"]) == {"area_mm2": area}, f"wrong result: {response}")
        for width, height in invalid:
            call = detached_call(cwd, {"width_mm": width, "height_mm": height})
            native_probe(validator, worker, cwd, "invoke", call, invalid=True)
    print(json.dumps({"fixture": "external_tool_conformance", "sha256": manifest["sha256"],
                      "wire": "v3", "export": "tool/v7", "list": 1,
                      "positive_invocations": len(valid), "schema_rejections": len(invalid),
                      "installed_in_core": False, "desktop_installer": False}, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("stage")
    build.add_argument("--worker", required=True, type=Path)
    build.add_argument("--package", required=True, type=Path)
    test = sub.add_parser("verify")
    test.add_argument("--package", required=True, type=Path)
    test.add_argument("--conformance", required=True, type=Path)
    args = parser.parse_args()
    if args.command == "stage":
        stage(args.worker, args.package)
    else:
        verify(args.package, args.conformance)


if __name__ == "__main__":
    main()
