#!/usr/bin/env python3
"""Exercise the fixed P5 counter from a real local stage plus mock host admission."""
from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
import shutil
import subprocess
import tempfile

CORE_TREE = "a08def9163b5e82efbce95de0da8e745deb2f4c9"
MODULES_TREE = "43cb54a16c1235235746fcfd50d53aa9f24cce72"
MANIFEST = "23eee76123d983878cd33f4b7860ca7ebf4b15796fb2a1a67bb698cb955a219f"
STAGE_SOURCE = {
    "package.py": "6aeca612cb8c89b09eccd4efba00bcd008fe4eb7bc0c41fb74d71a54d5deee0c",
    "package_manifest.py": "8dc9173893a8a5a52717b47026c51a0458782171945af7fe13f3e547cc85fc54",
    "LICENSE": "92b63b9b63eb11552591c4aeea9643c177929bb2b41faf8905dffe78cff6ac96",
}
PACKAGE = "proteus-example-stateful-counter"
VERSION = "0.1.0"
SLOT = "tool"
EXPORT = "example.counter"
CONTRACT = "v7"
ELF = "ba192077c19e5fa12a70655374a24a4bb982f9424068cda8b01347ac78db2270"
SIZE = 23624656
PINS = {
    "cli": "3797593002b2919769045373ad1ad0c82f2cafab536f65fbfaaea9a7ac888358",
    "reference": "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "storage": "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
    "policy": "a8d76bbd98c85930aa4794382ce8c5e5fc23eaf77fdc26fd9d3f012583472407",
    "schema": "1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048",
    "workflow": "f33541ee14afc14ad8e40d3f6ccb74134c988a091ae2de0135f4ee065e69da8b",
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    with path.open("rb") as disk:
        return hashlib.file_digest(disk, "sha256").hexdigest()


def regular_absolute(path):
    require(path.is_absolute() and path.is_file() and path.resolve(strict=True) == path,
            f"expected a regular absolute path without aliases: {path}")
    return path


def small_json(path):
    with path.open("rb") as data:
        raw = data.read(64 * 1024 + 1)
    require(len(raw) <= 64 * 1024, f"oversized JSON receipt: {path.name}")
    obj = json.loads(raw)
    require(type(obj) is dict, f"expected JSON object: {path.name}")
    return obj


@dataclass(frozen=True)
class Key:
    package: str
    version: str
    slot: str
    export: str
    contract: str
    executable_sha256: str


FIXED = Key(PACKAGE, VERSION, SLOT, EXPORT, CONTRACT, ELF)


@dataclass(frozen=True)
class Stage:
    key: Key
    binary: Path
    manifest_sha256: str


@dataclass(frozen=True)
class MockActivation:
    # Set by this test host, never read from installed package/config/receipt.
    key: Key
    owner: str


def receipt_stage(receipt: Path, stage_root: Path) -> Stage:
    data = small_json(regular_absolute(receipt))
    require(data.get("schema") == 1 and data.get("modules_tree") == MODULES_TREE,
            "unexpected staging receipt schema or installer source")
    require((data.get("package_id"), data.get("version")) == (PACKAGE, VERSION),
            "wrong staged package/version")
    require(data.get("export") == {
        "slot": SLOT, "module_id": EXPORT, "contract_version": CONTRACT,
    }, "unexpected staged export")
    require(data.get("source_sha256") == STAGE_SOURCE, "unexpected installer inputs")
    require((data.get("executable_sha256"), data.get("executable_size")) == (ELF, SIZE),
            "unexpected executable receipt")
    require(stage_root == receipt.parent / "installed", "wrong installed fixture root")
    manifest = regular_absolute(Path(data["manifest"]))
    binary = regular_absolute(Path(data["executable"]))
    require(manifest == stage_root / "share" / "modules" / PACKAGE / "module.json",
            "manifest not in the selected installed fixture root")
    require(binary == stage_root / "bin" / PACKAGE,
            "receipt does not point to the installed counter path")
    man = small_json(manifest)
    require((man.get("id"), man.get("version"), man.get("command"), man.get("exports"),
             man.get("sha256")) == (PACKAGE, VERSION, ["bin/" + PACKAGE], {SLOT: [EXPORT]}, ELF),
            "not the fixed staged counter descriptor")
    manifest_sha = digest(manifest)
    require(manifest_sha == data.get("manifest_sha256") == MANIFEST, "manifest digest changed")
    require(binary.stat().st_size == SIZE and digest(binary) == ELF,
            "installed counter must match the independently pinned executable")
    # This value is provenance, not a grant and not a source of command arguments.
    return Stage(FIXED, binary, manifest_sha)


def admit(stage: Stage | None, activation: MockActivation | None):
    if stage is None:
        return None, "no verified stage"
    if activation is None:
        return None, "no explicit mock activation"
    if stage.key != FIXED or activation.key != FIXED or activation.owner != "alpha":
        return None, "activation tuple does not match the fixed export"
    return (stage, activation), "admitted by test host"


def prepared_copy(src, dst, sha, executable=False):
    shutil.copyfile(regular_absolute(src), dst)
    require(digest(dst) == sha, f"bad fixture digest: {src.name}")
    dst.chmod(0o500 if executable else 0o400)
    return dst


def launch_probe(case, token, inputs):
    if token is None:
        require(not case.exists(), "denial must not create an app config or state")
        return None

    stage, grant = token
    case.mkdir(mode=0o700)
    work = case / "work"
    mount = case / "tool-state"
    scripts = case / "fixture"
    policy_dir = scripts / "crates/proteus-core/tests/fixtures"
    schema_dir = scripts / "examples/modules"
    for folder in (work, mount, policy_dir, schema_dir):
        folder.mkdir(parents=True)
    # Dispatch the authenticated bytes of the installed output, not an arbitrary
    # manifest command. Re-hash the private copy to close the receipt/path gap.
    approved = prepared_copy(stage.binary, case / PACKAGE, ELF, executable=True)
    pol = prepared_copy(inputs["policy"], policy_dir / "process_allow_all_policy.py", PINS["policy"])
    prepared_copy(inputs["schema"], schema_dir / "component_runtime.py", PINS["schema"])
    wf = prepared_copy(inputs["workflow"], schema_dir / "fixture-workflow.py", PINS["workflow"])
    cfg = {
        "active_provider": "fake",
        "providers": {"fake": {"provider": "fake", "model": "fake-tool-model"}},
        "tools": {"enabled": ["counter_read", "counter_bump"]},
        "modules": {"workflow": "state_fixture", "policy": "fixture_allow_all",
                    "session_storage": "jsonl"},
        "components": {
            "runner": {"command": "python3", "args": ["-B", str(wf)],
                       "exports": {"workflow": {"state_fixture": {}}}},
            "policy": {"command": "python3", "args": ["-B", str(pol)],
                       "exports": {"policy": {"fixture_allow_all": {}}}},
            "counter": {"command": str(approved), "cwd": str(mount),
                        "exports": {SLOT: {EXPORT: {}}}},
            "test-model": {"command": str(inputs["reference"]), "exports": {"model": {"fake": {}}}},
            "test-session-storage": {"command": str(inputs["storage"]),
                                     "exports": {"session_storage": {"jsonl": {}}}},
        },
        "module_config": {SLOT: {EXPORT: {"owner": grant.owner}},
                          "model": {"fake": {"implementation": "fake"}}},
    }
    cp = work / "app.json"
    cp.write_text(json.dumps(cfg), encoding="utf-8")
    env = dict(PATH="/usr/bin:/bin", LANG="C", **{
        name: str(work) for name in ("HOME", "TMPDIR", "XDG_CONFIG_HOME", "XDG_DATA_HOME",
                                     "XDG_CACHE_HOME", "XDG_STATE_HOME", "PROTEUS_HOME")
    })
    cmd = [str(inputs["cli"]), "--config", str(cp), "--cwd", str(work), "--new-session"]

    def call(prompt):
        proc = subprocess.run([*cmd, prompt], cwd=work, env=env, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=25, check=True)
        vals = [json.loads(line.removeprefix("COUNTER ")) for line in proc.stdout.splitlines()
                if line.startswith("COUNTER ")]
        require(vals and all(x == {"revision": 1, "value": 5} for x in vals),
                f"unexpected fixed counter result from Core: {vals!r}")
        return vals[0]

    db = mount / "counter-v1.sqlite"
    require(not db.exists(), "counter must begin absent")
    wrote = call("apply first synthetic change")
    require(db.is_file(), "the real worker did not create dedicated state")
    reopened = call("read synthetic counter")
    require(not (work / db.name).exists(), "state escaped the fixture mount")
    # No SQL/raw database reads from the launcher, including the assertion oracle.
    return {"write": wrote, "cold_reopen": reopened, "core_processes": 2}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("stage-root", "stage-receipt", "core-source", "cli", "reference",
                 "storage", "workflow", "scratch"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--exercise-fixed-counter", action="store_true",
                        help="explicitly run two local Core fixture processes after admission")
    args = parser.parse_args()
    core = args.core_source.resolve(strict=True)
    inputs = {name: getattr(args, name).resolve(strict=True)
              for name in ("cli", "reference", "storage", "workflow")}
    inputs["policy"] = core / "crates/proteus-core/tests/fixtures/process_allow_all_policy.py"
    inputs["schema"] = core / "examples/modules/component_runtime.py"
    for name, path in inputs.items():
        require(digest(regular_absolute(path)) == PINS[name], f"unknown fixture: {name}")

    stage = receipt_stage(args.stage_receipt.resolve(strict=True),
                          args.stage_root.resolve(strict=True))
    # Build the independent mocked input without consulting stage or file manifests.
    mock = MockActivation(FIXED, "alpha")
    neighbor = MockActivation(Key(PACKAGE, VERSION, SLOT, "example.counter.neighbor",
                                  CONTRACT, ELF), mock.owner)
    rows = [("S-A-", None, None, False), ("S-A+", None, mock, False),
            ("S+A-", stage, None, False), ("neighbor", stage, neighbor, False),
            ("S+A+", stage, mock, True)]
    report = {"scope": "synthetic host admission plus real installed bytes",
              "core_tree": CORE_TREE, "modules_tree": MODULES_TREE,
              "manifest_sha256": stage.manifest_sha256, "counter_sha256": ELF, "cases": {}}
    scratch = args.scratch.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="p19-fixed-admission-", dir=scratch) as temporary:
        root = Path(temporary)
        for name, source, grant, expected in rows:
            token, reason = admit(source, grant)
            require((token is not None) == expected, f"unexpected admission for {name}")
            outcome = {"admitted": expected, "reason": reason, "core_processes": 0}
            if not expected or args.exercise_fixed_counter:
                result = launch_probe(root / name, token, inputs)
                if result is not None:
                    outcome.update(result)
            report["cases"][name] = outcome
        require(sum(x["core_processes"] for x in report["cases"].values()) ==
                (2 if args.exercise_fixed_counter else 0), "unexpected process count")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
