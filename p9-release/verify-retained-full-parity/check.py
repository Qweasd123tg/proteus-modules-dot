"""Three no-build Portable cases using exact pinned scripts and inert fixtures."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch


def run_suite():
    import test_release_portable_compatibility as fixtures

    class OptInParity(fixtures.PortableCompatibilityTests):
        def run_flags(self, args):
            output = io.StringIO()
            with patch.dict(sys.modules, {"release_metadata": self.replacements["release_metadata"]}), \
                 patch("subprocess.run", side_effect=fixtures.forbidden), \
                 patch("subprocess.check_output", side_effect=fixtures.forbidden), \
                 contextlib.redirect_stdout(output):
                self.portable.main([*args, "--no-archive"])
            return output.getvalue()

        def test_full_manifest_parity_with_no_base(self):
            p = self.portable
            # Run actual manifest()/write_manifest(), with inert versions/commits
            # replacing the checks that would otherwise shell out to tools.
            metadata = fixtures.load("_compatibility_metadata", "release_metadata.py")
            metadata.command = lambda *args: "synthetic"
            metadata.source_record = lambda *args: {"commit": "synthetic", "dirty": False}
            metadata.version = lambda *args: "1.0.0"
            p.write_manifest = metadata.write_manifest
            self.replacements["release_metadata"].NOTICE_README = metadata.NOTICE_README
            missing = self.root / "does-not-exist"
            manifest = p.PORTABLE / "share/release-sources.json"
            args = ["--base", str(missing), "--full", "--debug"]
            with patch.object(p, "binary_hashes", side_effect=fixtures.forbidden), \
                 patch.object(p, "read_record", wraps=p.read_record) as reads:
                self.run_flags(args)
                usual = manifest.read_bytes()
                output = self.run_flags([*args, "--verify-retained"])
            self.assertIn("no base binaries (full rebuild)", output)
            self.assertEqual(manifest.read_bytes(), usual)
            self.assertEqual(p.publish.call_count, 2)
            self.assertEqual(json.loads(usual)["schema_version"], 1)
            self.assertNotIn("binary_sha256", json.loads(usual))
            self.assertNotIn("build_mode", json.loads(usual))
            self.assertEqual([call.kwargs for call in reads.call_args_list],
                             [{"verify_compatibility": True}, {"verify_compatibility": True}])
            self.assertFalse(missing.exists())

        def test_plan_parity_without_build_validate_lock_or_hash(self):
            p = self.portable
            before = fixtures.snapshot(self.root)
            args = ["--base", str(self.root / "missing"), "--full", "--plan"]
            with patch.object(p, "read_record", side_effect=fixtures.forbidden), \
                 patch.object(p, "binary_hashes", side_effect=fixtures.forbidden), \
                 patch.object(p, "update_lock", side_effect=fixtures.forbidden):
                self.assertEqual(self.run_flags(args), self.run_flags([*args, "--verify-retained"]))
            self.assertEqual(fixtures.snapshot(self.root), before)
            p.resolve.assert_not_called()
            p.publish.assert_not_called()
            p.run.assert_not_called()

        def test_present_empty_inventory_rejects_without_changing_destination(self):
            path = self.portable.PORTABLE / "share/release-sources.json"
            record = json.loads(path.read_text())
            record["binary_sha256"] = {}
            path.write_text(json.dumps(record))
            self.assert_rejected_unchanged(["--reuse-binaries", "--verify-retained"],
                "Retained binary inventory differs: module, proteus, proteus-native, "
                "share/extensions/sample/bin/extension")
            self.run_flags(["--reuse-binaries"])
            self.assertEqual(json.loads(path.read_text())["binary_sha256"], {})

    cases = ("test_full_manifest_parity_with_no_base",
             "test_plan_parity_without_build_validate_lock_or_hash",
             "test_present_empty_inventory_rejects_without_changing_destination")
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.TestSuite(OptInParity(case) for case in cases))
    return 0 if result.wasSuccessful() else 1


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 -I -B check.py <candidate Desktop root>")
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        raise SystemExit("Run with python3 -I -B")
    checkout = Path(sys.argv[1]).resolve()
    home = Path(__file__).resolve().parent
    for path in (home, Path("/tmp")):
        if shutil.disk_usage(path).free < 2**31:
            raise SystemExit("Need 2 GiB free on workspace and /tmp")
    for line in (home / "SCRIPTS-SHA256SUMS").read_text().splitlines():
        expected, filename = line.split(maxsplit=1)
        actual = hashlib.sha256((checkout / filename).read_bytes()).hexdigest()
        if actual != expected:
            raise SystemExit(f"Source pin mismatch: {filename}")
    with tempfile.TemporaryDirectory(prefix="fixtures-", dir=home) as temp:
        tempfile.tempdir = temp
        sys.pycache_prefix = str(Path(temp) / "unused-bytecode")
        sys.path.insert(0, str(checkout / "scripts"))
        return run_suite()


if __name__ == "__main__":
    raise SystemExit(main())
