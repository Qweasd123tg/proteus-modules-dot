"""Release-tool fixture; run separately against pristine and patched Desktop checkouts.

Usage: python3 wave93-release-symbol-inventory.py CHECKOUT SYNTHETIC_ELF {0,128}
The caller creates one ordinary Linux ELF with symbols and a GNU build ID and
reuses it for each variant. This witness never executes the supplied ELF.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    if not __debug__:
        raise SystemExit("This diagnostic needs Python assertions.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("synthetic_elf", type=Path)
    parser.add_argument("expected", choices=(0, 128), type=int)
    args = parser.parse_args()
    sys.path.insert(0, str(args.checkout.resolve() / "scripts"))
    import portable
    import release_symbols

    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        stage = root / "stage"
        bindir = stage / "bin"
        bindir.mkdir(parents=True)
        for index in range(128):
            (bindir / f"module-{index}").write_text(str(index))
        for name in ("a", "z"):
            package = stage / "share/extensions" / name
            package.mkdir(parents=True)
            (package / "extension.json").write_text(json.dumps({"command": ["extension-tool"]}))
            shutil.copy2(args.synthetic_elf, package / "extension-tool")
        call = [stage, ["extensions"], root / "debug"]
        glob, is_file = Path.glob, Path.is_file
        scans, probes = [], []

        def scanned(path, pattern, *args, **kwargs):
            if path == bindir:
                scans.append(pattern)
            return glob(path, pattern, *args, **kwargs)

        def classified(path, *args, **kwargs):
            if path.parent == bindir:
                probes.append(path.name)
            return is_file(path, *args, **kwargs)

        with patch.object(Path, "glob", scanned), patch.object(Path, "is_file", classified):
            portable.split_packaged_symbols(*call)
        assert (len(scans), len(probes)) == (int(args.expected > 0), args.expected)
        binaries = sorted((stage / "share/extensions").glob("*/extension-tool"))
        inventory = list(release_symbols.binary_paths(stage))
        assert len(inventory) == 130 and set(inventory) == set(binaries) | set(bindir.iterdir())
        ids = {release_symbols.build_id(path) for path in binaries}
        assert len(ids) == 1
        identifier, = ids
        debug = release_symbols.debug_file(root / "debug", identifier)
        hashes = [digest(path) for path in (*binaries, debug)]
        portable.split_packaged_symbols(*call)
        assert hashes == [digest(path) for path in (*binaries, debug)]
        for original in (bindir, stage / "share/extensions"):
            target = root / "moved"
            original.rename(target)
            original.symlink_to(target, target_is_directory=True)
            try:
                portable.split_packaged_symbols(*call)
            except SystemExit as error:
                assert "Unexpected linked binary directory" in str(error)
            else:
                raise AssertionError("symbol scan accepted linked root")
            original.unlink()
            target.rename(original)
        # The existing lexical guard skips paths reached via another spelling
        # of the stage. Reducing the input must not broaden that selection.
        alias = root / "stage-alias"
        alias.symlink_to(stage, target_is_directory=True)
        selected = []
        with patch.object(portable, "split_symbols",
                          side_effect=lambda programs, _: selected.extend(programs) or set()):
            portable.split_packaged_symbols(alias, ["extensions"], root / "debug")
        assert not selected
        print(json.dumps({"bin_scans": len(scans), "bin_file_probes": len(probes),
                          "default_inventory": len(inventory), "executable_sha256": hashes[:2],
                          "symbols_sha256": hashes[-1], "build_id": identifier}))


if __name__ == "__main__":
    main()
