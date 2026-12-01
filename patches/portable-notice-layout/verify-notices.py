"""Compare the real packaging entry point on exact clean source checkouts."""
import hashlib
import importlib.util
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
import sys


def load(label, desktop):
    sys.path.insert(0, str(desktop / "scripts"))
    try:
        spec = importlib.util.spec_from_file_location(label, desktop / "scripts/release_metadata.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.pop(0)


def snapshot(root):
    return {
        str(p.relative_to(root)): (
            stat.S_IMODE(p.stat().st_mode),
            hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None,
        )
        for p in root.rglob("*")
    }


before, after, core, modules, extensions = map(lambda x: Path(x).resolve(), sys.argv[1:])
with TemporaryDirectory() as scratch:
    results = []
    failures = []
    for label, desktop in (("before", before), ("after", after)):
        packager = load(label, desktop)
        root = Path(scratch) / label
        for name, source in (
            ("Proteus-core", core),
            ("Proteus-modules", modules),
            ("Proteus-desktop", desktop),
            ("Proteus-desktop-extensions", extensions),
        ):
            stale = root / "share/licenses" / name / "obsolete" / "NOTICE"
            stale.parent.mkdir(parents=True)
            stale.write_text("old")
            packager.install_component_notices(root, name, source)
            assert not stale.exists()
        results.append(snapshot(root))
        missing = Path(scratch) / "no-license"
        missing.mkdir(exist_ok=True)
        try:
            packager.install_component_notices(root, "Proteus-core", missing)
        except SystemExit as exc:
            failures.append(str(exc))
        else:
            raise AssertionError("a source without a root license was accepted")
        (missing / "LICENSE").write_text("fixture")
        try:
            packager.install_component_notices(root, "Proteus-modules", missing)
        except FileNotFoundError as exc:
            failures.append(str(Path(exc.filename).relative_to(missing)))
        else:
            raise AssertionError("a required nested notice was accepted as absent")
        (missing / "LICENSE").unlink()
    assert results[0] == results[1]
    assert len(failures) == 4 and failures[:2] == failures[2:]
    print(f'{sum(payload is not None for _, payload in results[0].values())} identical notice files, same modes and directories, stale notices removed, same two failure paths')
