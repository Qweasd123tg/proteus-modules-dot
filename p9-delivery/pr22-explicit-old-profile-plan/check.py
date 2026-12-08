"""Read-only assembly-plan compatibility for two release-pinned public profiles."""
import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

OLD_SOURCE = "52222101f566875c8ca102a522130fa172d3bede"
OLD_TREE = "97cc105759eed6c2235715f289f2da6d0ef5aa38"
NEW_TREE = "c67c5f8010688253f1b3a6f465aa3d97153e000d"
ELFS = {
    "stock": "17ee86d425285ff21da14c7bf19c04d9c028c32fb070b78489b6b0df0efd080a",
    "p5": "2ea6d7367e26ae8412d4b4473e66bf33c1b3ba2a704096573a2033760cbd0415",
}
PLANS = {
    "examples/configs/proteus.example.toml": (
        "dev-basic", "fake", "fake", "fake-tool-model", [],
        {"session_storage": "jsonl", "workflow": "coding.single_loop",
         "context": "simple", "policy": "ask_write", "model": "fake"},
    ),
    "configs/fixtures/restricted.toml": (
        "restricted", "chatgpt", "openai_codex", "gpt-6.2-sol", ["codex_compact"],
        {"session_storage": "jsonl", "workflow": "coding.codex_loop",
         "context": "codex_context", "policy": "codex_policy", "model": "openai_codex"},
    ),
}
INPUTS = (
    "configs/fragments/openai-chatgpt.toml",
    "configs/fragments/codex-behavior.toml",
    "configs/fragments/codex-profile.toml",
    "configs/fragments/restricted-components.toml",
    "configs/fragments/codex-subscription.toml",
    "configs/prompts/codex-default.md",
    *PLANS,
)
MISSING = "configs/fragments/codex-subscription.toml"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pin(path, want):
    with path.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == want


def materialize(root, inputs):
    root.mkdir()
    for name, data in inputs.items():
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)


def run(args):
    old, stock, p5 = (p.resolve(strict=True) for p in (args.source, args.stock, args.p5))
    assert subprocess.check_output(
        ["git", "-C", str(old), "rev-parse", OLD_SOURCE + "^{tree}"], text=True
    ).strip() == OLD_TREE
    pin(stock, ELFS["stock"])
    pin(p5, ELFS["p5"])
    out = args.scratch.parent.resolve(strict=True) / args.scratch.name
    for path in (out.parent, Path("/tmp")):
        assert shutil.disk_usage(path).free >= 2**31
    out.mkdir(mode=0o700)
    contents = {f: subprocess.check_output(["git", "-C", str(old), "show", OLD_SOURCE + ":" + f])
                for f in INPUTS}
    good, missing = out / "profiles", out / "missing-include"
    bad = {k: v for k, v in contents.items() if k != MISSING}
    materialize(good, contents)
    materialize(missing, bad)
    home, cwd = out / "home", out / "cwd"
    home.mkdir(); cwd.mkdir()
    env = {"PATH": "/usr/bin:/bin", "HOME": str(home), "XDG_CONFIG_HOME": str(home),
           "XDG_STATE_HOME": str(home), "XDG_DATA_HOME": str(home), "PROTEUS_HOME": str(home),
           "LANG": "C", "TZ": "UTC"}

    def inspect(cli, file):
        return subprocess.run([str(cli), "--cwd", str(cwd), "--config", str(file),
                               "inspect", "plan", "--format", "json"],
                              env=env, cwd=cwd, capture_output=True, timeout=12)

    observed = {}
    for name, expected in PLANS.items():
        old_plan = inspect(stock, good / name)
        new_plan = inspect(p5, good / name)
        assert old_plan.returncode == new_plan.returncode == 0, name
        assert old_plan.stdout == new_plan.stdout, name
        record = json.loads(new_plan.stdout)
        assert record["config_path"] == str(good / name) and not record["checks"]
        assert record["permission_mode"] == "normal"
        profile, profile_id, provider, model, hooks, slots = expected
        assert record["profile"] == profile and record["hooks"] == hooks
        assert record["model"] == {"profile_id": profile_id, "provider": provider, "name": model, "stream": True}
        assert {s["id"]: s["module_id"] for s in record["slots"] if s["module_id"]} == slots
        observed[profile] = {"model": record["model"], "hooks": hooks, "selected_modules": slots,
                             "planned_component_count": len(record["components"]),
                             "same_plan_on_both_cores": True}
    for cli in (stock, p5):
        invalid = inspect(cli, missing / "configs/fixtures/restricted.toml")
        assert invalid.returncode != 0 and b"codex-subscription.toml" in invalid.stderr
        assert not invalid.stdout
    for root, expected in ((good, contents), (missing, bad)):
        assert {f.relative_to(root).as_posix(): f.read_bytes()
                for f in root.rglob("*") if f.is_file()} == expected
    assert not list(home.iterdir()) and not list(cwd.iterdir())
    evidence = {"source_core": OLD_SOURCE, "source_tree": OLD_TREE, "candidate_tree": NEW_TREE,
                "elf_sha256": ELFS, "inputs_sha256": {f: sha(v) for f, v in contents.items()},
                "plans": observed, "missing_include_rejected_on_both_cores": True,
                "profile_trees_and_empty_home_unchanged": True}
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    if not __debug__:
        p.error("assertions must be enabled")
    for name in ("source", "stock", "p5", "scratch"):
        p.add_argument("--" + name, required=True, type=Path)
    run(p.parse_args())
