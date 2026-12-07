#!/usr/bin/env python3
"""Smoke one trusted prebuilt Content renderer, against a pinned Desktop Hello."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
HELPERS = {
    "wire.py": "486ad6421f62e1add82cff7fc3d21a8c2653785745be2089a64779cfa97fdb85",
    "schema.py": "a1dfa5a76c8caf130ef10071a8f0a86bfb1183537db9b268ee9785dad7d8f6ca",
}
LOCAL_FEATURE = "manifest.dependencies.core.v1"


def require(condition, explanation):
    if not condition:
        raise ValueError(explanation)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def run(package, fixture, sdk_tests, ui_only):
    sdk_tests = sdk_tests.resolve(strict=True)
    for helper, expected in HELPERS.items():
        require(sha(sdk_tests / helper) == expected, f"wrong Extensions source: {helper}")
    sys.path.insert(0, str(sdk_tests))
    from wire import hello_contract
    import schema

    host_path = HERE / "desktop-host-85bfbe76.json"
    require(sha(host_path) == "524f1219bc081becaab2dc60da347e350466146645c121014f83ebdcb95d71e3",
            "pinned Desktop Hello projection changed")
    host = read(host_path)

    package = package.resolve(strict=True)
    manifest = read(package / "extension.json")
    require(manifest["id"] == package.name, "manifest id must equal the package folder")
    required = manifest.get("required_features", [])
    require(isinstance(required, list) and all(isinstance(f, str) for f in required)
            and len(required) == len(set(required)), "invalid required_features")
    hello = hello_contract(manifest, json.dumps(host))  # independent, never the manifest's own list
    local = manifest.get("dependencies", {}).get("core", True) is False
    require(not local or LOCAL_FEATURE in required, "Core-free manifest must require its host feature")
    require(not ui_only or local, "manifest does not declare Core independence")

    command = manifest["command"]
    require(isinstance(command, list) and len(command) == 1 and isinstance(command[0], str),
            "this narrow check expects one bundled executable with no arguments")
    require("/" in command[0] and not Path(command[0]).is_absolute(),
            "manifest must use an explicit package-relative command, as Desktop does")
    executable = package / command[0]
    canonical = executable.resolve(strict=True)
    require(canonical == executable and canonical.is_relative_to(package) and canonical.is_file()
            and os.access(canonical, os.X_OK), "expected a regular, executable file inside package")
    artifact = sha(canonical)

    case = read(fixture)
    require(set(case) == {"language", "source", "expect"} and isinstance(case["source"], str),
            "case must contain language, source and expect")
    content = manifest["surfaces"]["content"]
    require(case["language"] in content.get("languages", []) + content.get("formats", []),
            "fixture language is not declared by the package")
    expected = case["expect"]
    require(set(expected) == {"type", "field", "contains"}
            and all(isinstance(s, str) and s for s in expected.values()), "invalid expected node")
    view, context, revision = "external:content-fixture", "external:window", 17
    with tempfile.TemporaryDirectory(prefix="proteus-single-renderer-") as temporary:
        folder = Path(temporary)
        workspace = folder / "workspace"
        workspace.mkdir()
        env = {name: str(folder) for name in ("HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME",
                                               "XDG_STATE_HOME", "XDG_CACHE_HOME")}
        env.update(PATH=os.defpath, LANG="C", TMPDIR=str(folder))
        frames = [
            {"type": "hello", **hello, "workspace": str(workspace), "server": {"origin": "", "token": ""}},
            {"type": "context", "context": context, "workspace": str(workspace), "session_dir": None,
             "window_visual": {"revision": 0, "preferences": {}}},
            {"type": "render", "context": context, "view": view, "surface": "content", "session_dir": None,
             "content": {"language": case["language"], "source": case["source"],
                         "context": {"languages": []}, "source_revision": revision}},
        ]
        child = subprocess.run([str(canonical)], cwd=package, env=env, timeout=10,
                               input="".join(json.dumps(frame) + "\n" for frame in frames),
                               text=True, encoding="utf-8", capture_output=True)
    require(child.returncode == 0, f"renderer exited {child.returncode}: {child.stderr[-1000:]}")
    output = [json.loads(line) for line in child.stdout.split("\n") if line]
    if output and output[0].get("type") == "capabilities":
        negotiated = output.pop(0)["features"]
        require(isinstance(negotiated, list) and all(f in hello["features"] for f in negotiated),
                "renderer advertised an unrequested feature")
    require(len(output) == 1 and output[0].get("type") == "view",
            "expected one ordinary view and no backend/client commands")
    response, = output
    require(response["view"] == view and response["source_revision"] == revision
            and response.get("session_dir") is None and "content_render" not in response,
            "wrong view, revision or unexpected session/negotiated render")
    root = response["root"]
    schema.check(unittest.TestCase(), root)
    require(any(node["type"] == expected["type"]
                and isinstance(node.get(expected["field"]), str)
                and expected["contains"] in node[expected["field"]] for node in schema.walk(root)),
            "renderer root did not match the authored case")
    require(sha(canonical) == artifact, "renderer executable changed during the check")
    return {"desktop_commit": host["commit"], "extension": manifest["id"], "artifact_sha256": artifact,
            "case_sha256": sha(fixture), "declares_ui_only": local,
            "wire": hello["protocol"], "core_server": False, "desktop_install": False}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--package", type=Path, required=True, help="already extracted, trusted package")
    cli.add_argument("--case", type=Path, required=True)
    cli.add_argument("--sdk-tests", type=Path, required=True, help="tests/ in Extensions f810494c")
    cli.add_argument("--ui-only", action="store_true", help="require an explicitly Core-free manifest")
    args = cli.parse_args()
    try:
        result = run(args.package, args.case, args.sdk_tests, args.ui_only)
    except (OSError, ValueError, KeyError, TypeError, AssertionError, subprocess.TimeoutExpired) as error:
        raise SystemExit(f"renderer smoke failed: {error}") from error
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
