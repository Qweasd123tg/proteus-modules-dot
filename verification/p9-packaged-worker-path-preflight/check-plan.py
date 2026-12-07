"""Check production inspect-plan output and the candidate package path preflight."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile

CORE = "341f261e522f307781631a4226e1c9896154c01a6f7a071b0382af1fabcf889b"
CONFIG = {
    "fixtures/restricted.toml": "fb32b2cd9f56c4b7c78991cfdf671c889ec99a65633a435a853811f3649f8079",
    "fragments/codex-behavior.toml": "62de121a19d6c3232ad5d8322fe622e4f0708ae47fac6030fc7a83610f63bb2e",
    "fragments/codex-profile.toml": "660d30b7d9e961d97406d8e46cf4f3366afae16292ef80beb4b51352d962d061",
    "fragments/codex-subscription.toml": "fc331a1112b71b21ad1aba84f1f8a79d6a98fbd95fca4b75d1b17da70969b2de",
    "fragments/openai-chatgpt.toml": "f4571c58e7b76d15a5a914c5a4cdaa53fddeff410e64c83f26739caa63e17fc7",
    "fragments/restricted-components.toml": "168581acad35f05622b440327af4157708d63662cf155435aebb6c856e5cbb9b",
    "prompts/codex-default.md": "1a4c7c3d0e81cc1b7593f328287a19e66bd851422ac69fbd3972cb1bd86acb19",
}
DESKTOP = {
    "smoke_portable.py": "29ec2472d1680e7290ff66d7837cdad063199d7912134a6e6a122f55fd3688b1",
    "component_names.py": "1c1869e44d4660672707c8ff4de1aacbdd7c0c0a1fb47bdc7d3f40bd18ac3942",
    "release_symbols.py": "012ead7e039f6fa30f85c37b9b353a445df2f4afb0bc3f424308b37ee8e506ed",
}

def ensure(ok, msg):
    if not ok:
        raise RuntimeError(msg)

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def match(path, sha):
    ensure(digest(path) == sha, f"unexpected contents: {path.name}")

def marker(path):
    path.touch(exist_ok=False)
    path.chmod(0o755)

def main():
    a = argparse.ArgumentParser(description=__doc__)
    for flag in ("cli", "configs", "desktop-scripts", "scratch"):
        a.add_argument("--" + flag, type=Path, required=True)
    v = a.parse_args()
    cli, config, desktop, parent = (getattr(v, key).resolve(strict=True) for key in
                                    ("cli", "configs", "desktop_scripts", "scratch"))
    match(cli, CORE)
    for name, sha in DESKTOP.items():
        match(desktop / name, sha)
    for name, sha in CONFIG.items():
        match(config / name, sha)
    ensure(min(shutil.disk_usage(parent).free, shutil.disk_usage("/tmp").free) >= 2**31,
           "less than 2 GiB on a required filesystem")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(desktop))
    verifier = runpy.run_path(str(desktop / "smoke_portable.py"), run_name="smoke_plan")
    names = verifier["RESTRICTED_SMOKE_WORKERS"]
    check = verifier["check_packaged_workers"]

    with tempfile.TemporaryDirectory(prefix="native-plan-", dir=parent) as scratch:
        root = Path(scratch)
        kit = root / "bundle"
        bin_dir = kit / "bin"
        home, tmp, workspace, fallback = [root / n for n in ("home", "tmp", "workspace", "fallback")]
        for p in (home, tmp, workspace, fallback):
            p.mkdir()
        bin_dir.mkdir(parents=True)
        config_copy = kit / "share/configs"
        for name in CONFIG:
            dest = config_copy / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(config / name, dest)
        overlay = root / "probe/configs/fixtures/native-plan.toml"
        overlay.parent.mkdir(parents=True)
        prompt_copy = overlay.parent.parent / "prompts/codex-default.md"
        prompt_copy.parent.mkdir()
        shutil.copyfile(config / "prompts/codex-default.md", prompt_copy)
        script = root / "synthetic-hook.mjs"
        script.write_text("export default function setup() {}\n")
        overlay.write_text("include = " + json.dumps(str(config_copy / "fixtures/restricted.toml")) + '\n' + '''active_provider = "fake"
[providers.fake]
provider = "fake"
model = "fake-tool-model"
stream = true
[agent_control]
surface = "none"
roles = []
[components.reference-model.exports.model.fake]
[module_config.model.fake]
implementation = "fake"
[modules]
hooks = ["codex_compact", "release_script"]
[components.release-script]
command = "proteus-hook-worker"
[components.release-script.exports.hook.release_script]
[module_config.hook.release_script]
entry = ''' + json.dumps(str(script)) + "\n")
        for name in sorted(names):
            marker(bin_dir / name)
        env = {k: str(home) for k in ("HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME",
                                      "XDG_STATE_HOME", "XDG_DATA_HOME", "PROTEUS_HOME")}
        env.update(LANG="C", PATH=os.pathsep.join((str(bin_dir), "/usr/bin", "/bin")),
                   TMPDIR=str(tmp))
        p = subprocess.run([str(cli), "--config", str(overlay), "--cwd", str(workspace),
                            "inspect", "plan", "--format", "json"],
                           env=env, cwd=workspace, capture_output=True, timeout=12, check=True)
        plan = json.loads(p.stdout)
        ensure(plan["schema_version"] == 4 and plan["checks"] == [] and
               plan["model"]["provider"] == "fake", "unexpected plan schema or input")
        declared = {part["command"] for part in plan["components"]}
        ensure(declared == names and len(names) == 16, "declared command inventory mismatch")
        path = os.pathsep.join((str(bin_dir), str(fallback)))
        mapped = check(kit, plan, path)
        ensure(mapped == {name: "bin/" + name for name in names}, "unknown portable mapping")

        name = "proteus-model-pack-module"
        def refuse():
            try:
                check(kit, plan, path)
            except RuntimeError as e:
                ensure(name in str(e), "unexpected error")
            else:
                raise RuntimeError("phantom staged worker accepted")

        # Non-program fixtures. Never execute the empty files.
        (bin_dir / name).unlink()
        marker(fallback / name)
        refuse()
        (bin_dir / name).symlink_to(fallback / name)
        refuse()
        ensure(not any(workspace.iterdir()), "inspect unexpectedly modified workspace")
    print(json.dumps({
        "core_tree": "df224f14a01ac24aaa480e3d6ebd897963753366",
        "cli_sha256": CORE,
        "stock_configs_commit": "52222101f566875c8ca102a522130fa172d3bede",
        "plan_schema": 4, "components": len(plan["components"]),
        "unique_paths": len(mapped), "packaged_paths": mapped,
        "checks": ["native_inspect_plan", "staged_path_names",
                   "missing_does_not_fall_back", "outward_link_rejected"],
        "placeholder_executables_run": False,
        "full_package_built": False,
    }, indent=2))

if __name__ == "__main__":
    main()
