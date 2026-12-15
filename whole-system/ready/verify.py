"""Real Cargo graph for every shipped package plus a tiny, offline CLI regression.

python3 -B verify.py STOCK_EXTENSIONS PATCHED_EXTENSIONS DESKTOP
No real providers, network, GUI or SDK processes. All executed Rust in the last
test is generated here; its sole output is a compile-time feature bit.
"""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

before, after, desktop = map(lambda x: Path(x).resolve(), sys.argv[1:])
env = dict(os.environ, CARGO_NET_OFFLINE="true", CARGO_INCREMENTAL="0",
           CARGO_BUILD_JOBS="1", PYTHONDONTWRITEBYTECODE="1")
os.environ.update(env)


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(root, *command):
    return subprocess.check_output(list(command), cwd=root, env=env, text=True)


def graph(names):
    args = [arg for name in names for arg in ("-p", "extension-" + name)]
    out = run(after, "cargo", "tree", "--locked", "--offline", "-e", "normal",
              "--prefix", "none", "--format", "{p}|{f}", *args)
    sdk = set(line.split("|", 1)[1].removesuffix(" (*)") for line in out.splitlines()
              if line.startswith("proteus-extension v"))
    assert len(sdk) == 1, (names, sdk)
    return sdk.pop(), any(line.startswith("ureq v") for line in out.splitlines())


def groups():
    old, new = load(before / "package.py"), load(after / "package.py")
    dirs = sorted(p.parent for p in (after / "packages").glob("*/Cargo.toml"))
    observed = [[p.name for p in group] for group in new.sdk_groups(dirs).values()]
    original = [[p.name for p in dirs if (p.name in old.HTTP_FREE_PACKAGES) == isolated]
                for isolated in (False, True)]
    assert observed == original
    assert len(observed) == 2
    for names in observed:
        combined = graph(names)
        for name in names:
            assert graph([name]) == combined, (name, names)
        print("real SDK:", names, "features + ureq:", combined)
    cmd = ["cargo", "metadata", "--locked", "--no-deps", "--offline", "--format-version=1"]
    with tempfile.TemporaryDirectory() as directory:
        fresh = dict(env, CARGO_HOME=directory)
        data = json.loads(subprocess.check_output(cmd, cwd=after, env=fresh))
        assert len(data["packages"]) == len(dirs) + 1
    print("empty CARGO_HOME offline metadata OK; standalone vs grouped:", len(dirs))


def fixture(root):
    (root / "sdk/src").mkdir(parents=True)
    (root / "Cargo.toml").write_text('''[workspace]
members = ["sdk", "packages/*"]
resolver = "3"
[workspace.dependencies]
proteus-extension = { path = "sdk" }
[profile.release]
strip = true
''')
    (root / "sdk/Cargo.toml").write_text('''[package]
name = "proteus-extension"
version = "0.0.1"
edition = "2024"
[features]
default = ["http-api"]
http-api = []
''')
    (root / "sdk/src/lib.rs").write_text('pub const HTTP: bool = cfg!(feature="http-api");')
    for name, dep in [
        ("files", "proteus-extension.workspace = true"),
        ("new-client", 'sdk = { package = "proteus-extension", path = "../../sdk", default-features = false }'),
        ("terminal", 'proteus-extension = { path = "../../sdk", default-features = false }'),
    ]:
        path = root / "packages" / name
        (path / "src").mkdir(parents=True)
        (path / "Cargo.toml").write_text(f'''[package]
name = "extension-{name}"
version = "0.0.1"
edition = "2024"
[[bin]]
name = "{name}"
path = "src/main.rs"
[dependencies]
{dep}
''')
        (path / "extension.json").write_text(json.dumps({
            "id": name, "title": name, "protocol": 1, "surfaces": {"panel": {"title": name}},
            "command": ["bin/" + name]}))
        (path / "LICENSE-GPL").write_text("test data")
        lib = "sdk" if name == "new-client" else "proteus_extension"
        (path / "src/main.rs").write_text(f'fn main() {{ println!("{{}}", {lib}::HTTP); }}')
    run(root, "cargo", "generate-lockfile", "--offline")


def witness():
    launcher = load(desktop / "scripts/runtime_paths.py")
    with tempfile.TemporaryDirectory(prefix="sdk-groups-") as directory:
        root = Path(directory)
        env["CARGO_TARGET_DIR"] = str(root / "target")
        fixture(root)
        expected = {"files": "true", "new-client": "false", "terminal": "false"}
        for repo, variant in ((before, "before"), (after, "after")):
            shutil.copy2(repo / "package.py", root / "package.py")
            bundle = root / variant
            run(root, sys.executable, "-B", "package.py", "--bundle", str(bundle))
            run(root, sys.executable, "-B", "package.py", "--dev")
            run(root, sys.executable, "-B", "package.py", "--output", str(root / "zips"))
            unpacked = root / ("unpacked-" + variant)
            for name in expected:
                with zipfile.ZipFile(root / f"zips/{name}.zip") as archive:
                    assert archive.testzip() is None
                    archive.extractall(unpacked / name)
                    for item in archive.infolist():
                        (unpacked / name / item.filename).chmod(item.external_attr >> 16 & 0o777)
            for path in (bundle, unpacked, root / "packages"):
                launcher.require_extensions(path, hint="fixture", native=desktop, bundled=True)
                values = {name: run(root, str(path / name / "bin" / name)).strip()
                          for name in expected}
                print("witness", variant, path.name, values)
                if variant == "before":
                    assert values["new-client"] == "true"
                    assert (values["terminal"] == "true") == (path == root / "packages")
                else:
                    assert values == expected
        run(root, sys.executable, "-B", "package.py", "--package", "new-client", "--dev")
        assert run(root, "packages/new-client/bin/new-client").strip() == "false"
        print("selected standalone agrees with all three patched modes")


if __name__ == "__main__":
    groups()
    witness()
