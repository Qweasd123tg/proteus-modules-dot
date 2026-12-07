#!/usr/bin/env python3
"""Exercise the pinned portable entry point with inert files only."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

COMMIT = "85bfbe765abe8c43f08b4ad76935e7a767fe5012"
SOURCE_HASHES = {
    "_fixture_source.py": "f47a108f99f7745597dad46e2f1ae7de2f864bc26f5d236ce1ccdac291928e54",
    "component_names.py": "1c1869e44d4660672707c8ff4de1aacbdd7c0c0a1fb47bdc7d3f40bd18ac3942",
    "portable.py": "a776b5f77c9c843a24e45d1897d81b4cc73a28542235716946a3a007605833f1",
    "portable_state.py": "8236954a3ede7dcccb392ffd5da3c64ed378f358f916421c55f2a7370214d9d8",
    "release_symbols.py": "012ead7e039f6fa30f85c37b9b353a445df2f4afb0bc3f424308b37ee8e506ed",
    "runtime_paths.py": "4273270ca7ca612142c9553fb8714b96e0cdceaadc061630fb3c4946a2eba1d7",
    "test_release_portable_compatibility.py": "0a2749e6988b7c5e2ca0dbfcbfa20690c4b9288e15b0cf44858d175b8af53355",
}


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def report(scripts):
    for name, expected in SOURCE_HASHES.items():
        actual = hashlib.sha256((scripts / name).read_bytes()).hexdigest()
        check(actual == expected, f"Wrong pinned source: {name}")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(scripts))
    with tempfile.TemporaryDirectory(prefix="portable-provenance-") as temporary:
        root = Path(temporary)
        # Do not read unverified pre-existing bytecode from the input checkout.
        sys.pycache_prefix = str(root / "unused-bytecache")
        import test_release_portable_compatibility as f

        p, state, _ = f.load_portable()
        p.NATIVE = root / "desktop"
        p.BUILD = root / "build"
        p.PORTABLE = p.BUILD / "Proteus"
        base = root / "base"
        dest = p.PORTABLE
        # The only builder used by this fixture is an inert Desktop writer.
        p.limit = lambda: None
        p.install_component_notices = f.forbidden  # No builds or notice copying.
        p.source_record = lambda name, source: {"commit": f"new-fixture-{name}"}
        p.version = lambda source: "fixture-v2"
        f.put(p.NATIVE / "src/declarative/protocol.rs", "pub const PROTOCOL: u32 = 4;\n")

        def install_desktop(stage, flags):
            check(not flags, "Fixture must use debug path (no symbol splitting)")
            f.put(stage / "bin/proteus-native", "inert rebuilt Desktop", executable=True)

        p.install_desktop = install_desktop

        def run(*args):
            with contextlib.redirect_stdout(io.StringIO()), \
                 patch("subprocess.run", side_effect=f.forbidden), \
                 patch("subprocess.check_output", side_effect=f.forbidden), \
                 patch.object(p, "install_component_notices",
                              lambda stage, name, source: f.put(stage / "share/licenses" / name / "LICENSE")):
                p.main(["--base", str(base), "--no-archive", *args])

        record = Path("share/release-sources.json")
        worker = Path("bin/module")
        modules = state.SOURCE_NAMES["modules"]
        f.seed(base, state)
        f.seed(dest, state)
        prior = state.read_record(base)
        prior.update(build_mode="partial", build_components=["modules"],
                     binary_sha256=state.binary_hashes(base))
        (base / record).write_text(json.dumps(prior, indent=2) + "\n", encoding="utf-8")
        clean = f.snapshot(base)
        baseline_digest = prior["binary_sha256"][worker.name]

        run("--reuse-binaries")
        check(f.snapshot(dest) == clean, "Clean reuse must copy all bytes and modes")
        check(state.binary_hashes(dest) == prior["binary_sha256"], "Clean inventory mismatch")

        f.put(base / worker, "inert replacement module", executable=True)
        modified = f.snapshot(base)
        actual_digest = hashlib.sha256((base / worker).read_bytes()).hexdigest()
        check(actual_digest != baseline_digest, "Replacement must actually differ")

        run("--reuse-binaries")
        check(f.snapshot(dest) == modified, "Reuse must still copy the changed local base intact")
        saved = state.read_record(dest, verify_compatibility=True)
        actual = state.binary_hashes(dest)
        drift = sorted(k for k in actual if actual[k] != saved["binary_sha256"][k])
        check(drift == [worker.name] and actual[worker.name] == actual_digest,
              "Only the inert worker should have a stale recorded digest")

        run("--components", "desktop", "--debug")
        staged = state.read_record(dest, verify_compatibility=True)
        check(staged["binary_sha256"] == state.binary_hashes(dest), "Partial update did not rehash")
        check(staged["binary_sha256"][worker.name] == actual_digest and
              staged["sources"][modules] == prior["sources"][modules] and
              staged["build_components"] == ["desktop"] and f.snapshot(base) == modified,
              "Partial update should rehash retained bytes, not advance their source record")

        legacy = f.record(state)
        (base / record).write_text(json.dumps(legacy), encoding="utf-8")
        run("--reuse-binaries")
        check("binary_sha256" not in state.read_record(dest, verify_compatibility=True),
              "Inventory-free base should not gain hash provenance")

        before_failure = f.snapshot(dest)
        f.extension_files(base / "share/extensions", protocol=5)
        bad_base = f.snapshot(base)
        try:
            run("--reuse-binaries")
        except SystemExit as error:
            check("another protocol" in str(error), "Wrong negative-control failure")
        else:
            raise AssertionError("Compatibility negative control unexpectedly published")
        check(f.snapshot(dest) == before_failure and f.snapshot(base) == bad_base and
              not list(p.BUILD.glob("Proteus.next-*")) and not (p.BUILD / "Proteus.previous").exists(),
              "Failed structural check must not touch base or destination or leave a stage")
    return {
        "desktop_commit": COMMIT,
        "clean_reuse": "identical bytes and modes; digests match",
        "changed_reuse": {"only_drift": drift, "recorded_sha256": baseline_digest,
                          "actual_sha256": actual_digest},
        "desktop_only_partial": "retained worker digest refreshed, its source commit retained",
        "inventory_absent": "no digest claim introduced by reuse",
        "compatibility_negative_control": "different extension protocol rejected; previous destination intact",
    }


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: check.py <pinned Desktop scripts directory>")
    print(json.dumps(report(Path(sys.argv[1]).resolve()), indent=2))
