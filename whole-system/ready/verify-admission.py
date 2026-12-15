"""One synthetic CLI installation against Desktop's native manifest reader.

Linux: python3 -B verify-admission.py STOCK_EXT PATCHED_EXT DESKTOP CORE [RUST_DEPS]
RUST_DEPS, if supplied, must contain a compatible set of native Rust rlibs.
Otherwise the offline Cargo cache must provide anyhow, serde and serde_json.
"""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

before, after, desktop, core, *deps = [Path(s).resolve() for s in sys.argv[1:]]
assert sys.platform == "linux"
env = dict(os.environ, CARGO_NET_OFFLINE="true", CARGO_INCREMENTAL="0",
           CARGO_BUILD_JOBS="1", PYTHONDONTWRITEBYTECODE="1")


def compile_reader(root):
    # Compile discover_presence and parse from the actual client. The test
    # never uses the graphical icon registry, runtime revisions or preferences.
    source = root / "src"
    for name in ("manifest.rs", "badge_place.rs", "protocol/advertised.rs"):
        location = Path("src/declarative") / name
        (root/location).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(desktop/location, root/location)
    shutil.copyfile(core/"crates/proteus-kernel-contracts/src/extension_metadata.rs",
                    source/"extension_metadata.rs")
    (source/"main.rs").write_text('''
#![allow(dead_code)]
extern crate self as proteus_contracts;
mod extension_metadata;
mod preferences {pub fn config_dir() -> Option<std::path::PathBuf> {unreachable!()}}
mod declarative {
    pub mod badge_place;
    pub mod manifest;
    #[path="protocol/advertised.rs"] pub mod protocol;
    mod session { pub enum Update { State{}, Other } }
    mod generation {
        pub fn selected(_: &std::path::Path, _: &std::path::Path)
            -> Option<std::path::PathBuf> {unreachable!()}
    }
    mod icons { pub fn lucide(_: &str) -> Option<()> {unreachable!()} }
}
fn main() {
    let mut args = std::env::args_os().skip(1).map(std::path::PathBuf::from);
    let bundled = args.next().unwrap();
    let user = args.next();
    let (items, problems) = declarative::manifest::discover_presence(&bundled, user.as_deref());
    for item in items {
        let origin = if item.dir.parent() == Some(&*bundled) {"bundled"} else {"user"};
        println!("{}:{}", origin, item.id);
    }
    for problem in problems { println!("error:{}", problem.error); }
}
''')
    if deps:
        flags = []
        for name in ("anyhow", "serde", "serde_json"):
            [lib] = deps[0].glob("lib" + name + "-*.rlib")
            flags.extend(("--extern", f"{name}={lib}"))
        subprocess.run(["rustc", "--edition=2024", "-C", "strip=symbols", "-C", "debuginfo=0",
                        "-L", f"dependency={deps[0]}", *flags, source/"main.rs", "-o", root/"reader"],
                       cwd=root, env=dict(env, CARGO_MANIFEST_DIR=str(root)), check=True)
        return root/"reader"
    (root/"Cargo.toml").write_text('''[package]
name = "reader"
version = "0.0.1"
edition = "2024"
[dependencies]
anyhow = "1"
serde = {version = "1", features = ["derive"]}
serde_json = "1"
[profile.dev]
debug = 0
''')
    subprocess.run(["cargo","build","--offline","--quiet"], cwd=root, check=True,
                   env=dict(env, CARGO_TARGET_DIR=str(root/"target")))
    return root/"target/debug/reader"


def check(root):
    reader = compile_reader(root/"reader")
    loader = importlib.util.spec_from_file_location("runtime_paths", desktop/"scripts/runtime_paths.py")
    launcher = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(launcher)
    compat = launcher.desktop_compatibility(desktop)
    package = root/"packages/probe"
    (package/"src").mkdir(parents=True)
    (root/"Cargo.toml").write_text('''[workspace]
members = ["packages/probe"]
exclude = ["reader"]
resolver = "3"
[profile.release]
strip = true
''')
    (package/"Cargo.toml").write_text('''[package]
name = "extension-probe"
version = "0.0.1"
edition = "2024"
[[bin]]
name = "probe"
path = "src/main.rs"
''')
    (package/"src/main.rs").write_text("fn main() {}")
    (package/"LICENSE-GPL").write_text("test fixture")
    base = root/"portable"
    (base/"bin").mkdir(parents=True)
    (base/"bin/proteus-native").touch(mode=0o755)
    bundle = base/"share/extensions"
    bundle.mkdir(parents=True)
    record = base/"share/release-sources.json"
    env["CARGO_TARGET_DIR"] = str(root/"target")
    subprocess.run(["cargo", "generate-lockfile", "--offline"], cwd=root, env=env, check=True)
    original = {"id":"probe", "title":"Probe", "command":["bin/probe"],
                "protocol":compat["desktop_protocol"],"surfaces":{"panel":{"title":"Probe"}},
                "required_features":["widgets.selection.v1"]}

    def install(manifest, bad=False):
        (package/"extension.json").write_text(json.dumps(manifest))
        result = subprocess.run([sys.executable, "-B", "package.py", "--package", "probe",
                                 "--install-for", base], env=env, cwd=root,
                                text=True, capture_output=True, timeout=15)
        assert (result.returncode != 0) == bad, result
        if bad:
            assert "Installed" not in result.stdout
        elif new:
            assert "Bundled IDs take precedence" in result.stdout
        else:
            assert "to load the installed packages" in result.stdout

    def presence():
        return subprocess.check_output([reader, bundle, user], text=True, env=env).splitlines()

    def snapshot():
        return {p.relative_to(user):p.read_bytes() for p in user.rglob("*") if p.is_file()}

    for repo, new in ((before, False), (after, True)):
        config = root/("after" if new else "before")
        user = config/"dev.proteus.native/extensions"
        env["XDG_CONFIG_HOME"] = str(config)
        shutil.copyfile(repo/"package.py", root/"package.py")
        record.write_text(json.dumps(compat))
        install(original)
        assert presence() == ["user:probe"]
        old = snapshot()
        (bundle/"probe").mkdir()
        install(original)
        assert len(presence()) == 1 and presence()[0].startswith("error:cannot read")
        (bundle/"probe").rmdir()
        assert presence() == ["user:probe"]
        install(dict(original, required_features=original["required_features"] * 2), bad=new)
        if new:
            assert presence() == ["user:probe"] and snapshot() == old
        else:
            assert "unsupported or duplicate" in presence()[0]
        install(original)
        record.write_text(json.dumps(dict(compat,desktop_protocol=1 << 32)))
        install(dict(original,protocol=1 << 32), bad=new)
        if new:
            assert presence() == ["user:probe"] and snapshot() == old
        else:
            assert "4294967296" in presence()[0]
        print("after" if new else "before",
              "2 invalid installs rejected, prior package intact" if new else "2 invalid installs published",
              "| empty bundled folder continues to reserve the ID")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="extension-admission-") as directory:
        check(Path(directory))
