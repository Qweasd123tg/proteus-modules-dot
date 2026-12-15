"""Linux: exercise the two real publication paths' common lock, without a GUI.

python3 -B verify-lock.py STOCK_EXTENSIONS PATCHED_EXTENSIONS DESKTOP
Uses only stdlib, rustc and Cargo. The single-package fixture is generated here.
"""
from contextlib import contextmanager
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

before, after, desktop = map(lambda x: Path(x).resolve(), sys.argv[1:])
env = dict(os.environ, CARGO_NET_OFFLINE="true", CARGO_INCREMENTAL="0",
           CARGO_BUILD_JOBS="1", PYTHONDONTWRITEBYTECODE="1")
assert sys.platform == "linux"


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fixture(root):
    source = (desktop / "src/declarative/generation.rs").read_text()
    start = source.index("pub(super) fn lock_root(")
    lock = source[start:source.index("\n}", start) + 2]
    (root / "Cargo.toml").write_text('''[workspace]
members = ["packages/probe"]
resolver = "3"
[profile.release]
strip = true
''')
    probe = root / "packages/probe"
    (probe / "src").mkdir(parents=True)
    (probe / "Cargo.toml").write_text('''[package]
name = "extension-probe"
version = "0.0.1"
edition = "2024"
[[bin]]
name = "probe"
path = "src/main.rs"
''')
    (probe / "src/main.rs").write_text('''
mod generation {
    use std::{path::Path, fs::File, io::Result};
''' + lock + '''
}
fn main() -> std::io::Result<()> {
    use std::io::Write;
    let Some(root) = std::env::args_os().nth(1) else {return Ok(())};
    let root = std::path::Path::new(&root);
    if std::env::args_os().nth(2).is_some() {
        let reader = std::fs::File::open(root)?;
        match reader.try_lock() {
            Ok(_) => println!("free"),
            Err(std::fs::TryLockError::WouldBlock) => println!("busy"),
            Err(std::fs::TryLockError::Error(error)) => return Err(error),
        }
    } else {
        let _guard = generation::lock_root(root)?;
        println!("held");
        std::io::stdout().flush()?;
        std::io::stdin().read_line(&mut String::new())?;
    }
    Ok(())
}
''')
    compat = load(desktop / "scripts/runtime_paths.py").desktop_compatibility(desktop)
    (probe / "extension.json").write_text(json.dumps({
        "id": "probe", "title": "Probe", "protocol": compat["desktop_protocol"],
        "surfaces": {"panel": {"title": "Probe"}}, "command": ["bin/probe"]}))
    (probe / "LICENSE-GPL").write_text("test fixture")
    (probe / "asset").write_text("v1")
    portable = root / "base"
    (portable / "bin").mkdir(parents=True)
    (portable / "bin/proteus-native").touch(mode=0o755)
    (portable / "share").mkdir()
    (portable / "share/release-sources.json").write_text(json.dumps(compat))
    env["CARGO_TARGET_DIR"] = str(root / "target")
    for args in (["generate-lockfile"], ["build", "--release", "--locked", "--quiet"]):
        subprocess.run(["cargo", *args, "--offline"], env=env, cwd=root, check=True, timeout=60)
    return root / "target/release/probe", probe, portable


def snapshot(path):
    return {str(p.relative_to(path)): (p.stat().st_mode, p.read_bytes() if p.is_file() else None)
            for p in path.rglob("*")}


@contextmanager
def hold(binary, directory):
    with subprocess.Popen([binary, directory], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True) as process:
        try:
            assert process.stdout.readline() == "held\n"
            yield
        finally:
            process.stdin.close()
            assert process.wait(timeout=5) == 0


def main(root):
    binary, source, portable = fixture(root)

    def state(directory):
        return subprocess.check_output([binary, directory, "try"], text=True, timeout=3).strip()

    def install(busy=False):
        process = subprocess.run([sys.executable, "-B", "package.py", "--package", "probe",
                                  "--install-for", portable], env=env, cwd=root,
                                 text=True, capture_output=True, timeout=15)
        if busy:
            assert process.returncode != 0 and "directory is busy" in process.stderr, process
            assert "Installed" not in process.stdout and "Restart" not in process.stdout
        else:
            assert process.returncode == 0 and "Installed" in process.stdout, process

    for repo, variant in ((before, "before"), (after, "after")):
        shutil.copy2(repo / "package.py", root / "package.py")
        config = root / variant
        env["XDG_CONFIG_HOME"] = str(config)
        directory = config / "dev.proteus.native/extensions"
        assert not directory.exists()
        asset = directory / "probe/asset"
        (source / "asset").write_text("v1")
        install()
        assert asset.read_text() == "v1"
        old = snapshot(directory)
        (source / "asset").write_text("v2")
        with hold(binary, directory):
            assert state(directory) == "busy"
            install(busy=variant == "after")
            assert (snapshot(directory) == old) == (variant == "after")
            print(variant, "during Rust lock:", asset.read_text())
        assert state(directory) == "free"
        with hold(binary, portable):
            install()
        assert asset.read_text() == "v2"
        print(variant, "retry with independent directory locked: v2")

    package = load(after / "package.py")
    other = root / "fresh"
    other.mkdir()
    with hold(binary, other):
        try:
            package.selected_install({source: binary}, other, package.ready_desktop(portable))
        except SystemExit as error:
            assert "directory is busy" in str(error)
        else:
            raise AssertionError("first install under contention was not refused")
        assert not list(other.iterdir())
    count = {}
    probes = {"stage_package": "free", "replaceable": "busy", "exchange_directories": "busy"}
    for name, required in probes.items():
        fn = getattr(package, name)

        def observed(*args, name=name, required=required, fn=fn):
            assert state(directory) == required, name
            count[name] = count.get(name, 0) + 1
            if name == "exchange_directories":
                try:
                    package.publish_installs(directory, [])
                except ValueError as error:
                    assert "directory is busy" in str(error)
                else:
                    raise AssertionError("nested publication unexpectedly acquired root")
                raise OSError("injected failure")
            return fn(*args)
        setattr(package, name, observed)
    prior = snapshot(directory)
    try:
        package.selected_install({source: binary}, directory, package.ready_desktop(portable))
    except SystemExit as error:
        assert "injected failure" in str(error)
    else:
        raise AssertionError("failure not propagated")
    assert set(count) == set(probes)
    assert state(directory) == "free" and snapshot(directory) == prior
    print("new package busy: no files; staged unlocked; preflight + exchange locked;"
          " nested retry refused; failure released lock, previous bytes unchanged")
    package = load(after / "package.py")
    for name in ("probe", "aux"):
        file = directory / name
        if not file.exists():
            shutil.copytree(directory / "probe", file)
            entry = file / "extension.json"
            spec = json.loads(entry.read_text())
            spec["id"] = name
            entry.write_text(json.dumps(spec))
    stage = root / "staged"
    shutil.copytree(directory, stage)
    (stage / "probe/asset").write_text("v3")
    old_aux = snapshot(directory / "aux")
    announce = []
    exchange = package.exchange_directories

    def publish(staged, dest):
        if dest.name == "aux":
            raise OSError("second unavailable")
        exchange(staged, dest)

    def receipt(text, **kwargs):
        assert state(directory) == "free"
        announce.append(text)

    with (patch.object(package, "exchange_directories", publish),
          patch.object(package, "print", receipt, create=True)):
        try:
            package.publish_installs(directory, [(stage/name, directory/name)
                                                 for name in ("probe", "aux")])
        except OSError as error:
            assert "second unavailable" in str(error)
        else:
            raise AssertionError("second publish unexpectedly succeeded")
    assert announce == [f"Installed {directory / 'probe'}"]
    assert asset.read_text() == "v3" and snapshot(directory / "aux") == old_aux
    print("second exchange failed: one receipt emitted outside lock; prior second package preserved")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="proteus-install-lock-") as temp:
        main(Path(temp))
