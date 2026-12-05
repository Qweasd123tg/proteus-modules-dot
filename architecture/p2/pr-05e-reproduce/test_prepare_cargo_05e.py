"""Offline fake Git/TOML/metadata tests: no Cargo and no project sources."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch

import prepare_cargo_05e as prep


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args]).decode().strip()


class Fixture(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="05e fixture ц ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.core, self.modules = self.root / "core", self.root / "modules"
        for repo in (self.core, self.modules):
            repo.mkdir()
            git(repo, "init", "-q")
            (repo / "Cargo.lock").write_text("# fixture\n")
        for name in prep.LOCAL_PACKAGES:
            manifest = self.core / "crates" / name / "Cargo.toml"
            manifest.parent.mkdir(parents=True)
            manifest.write_text(f'[package]\nname = "{name}"\n')
        (self.core / "Cargo.toml").write_text("[workspace]\n")
        (self.modules / ".gitignore").write_text("ignored\n")
        (self.modules / "script.sh").write_text("# fixture mode\n")
        os.chmod(self.modules / "script.sh", 0o755)
        self.original = ("[workspace.dependencies]\n" + "".join(
            f'{name} = {{ git = "{prep.UPSTREAM_GIT}", rev = "{prep.UPSTREAM_REV}"'
            + (", default-features = false" if name == "proteus-module-sdk" else "")
            + " }\n" for name in prep.PINS)).encode()
        self.manifest = self.modules / "Cargo.toml"
        self.manifest.write_bytes(self.original)
        worker = self.modules / "components" / "session-storage-module" / "Cargo.toml"
        worker.parent.mkdir(parents=True)
        worker.write_text(f'[package]\nname = "{prep.WORKER}"\n')
        for repo in (self.core, self.modules):
            git(repo, "add", "-A")
        self.ct, self.mt = (git(repo, "write-tree") for repo in (self.core, self.modules))

    def helper(self, *args):
        out, err = StringIO(), StringIO()
        with patch.multiple(prep, CORE_TREE=self.ct, MODULES_TREE=self.mt), \
                patch.object(sys, "argv", ["prepare", "--scratch", str(self.root), *map(str, args)]), \
                redirect_stderr(err), redirect_stdout(out):
            try:
                prep.main()
            except SystemExit as exc:
                return exc.code, err.getvalue()
        return 0, json.loads(out.getvalue())

    def verify_refused_unchanged(self, reason):
        before = self.manifest.read_bytes()
        rc, out = self.helper("--apply")
        self.assertEqual(rc, 1)
        self.assertIn(reason, out)
        self.assertEqual(self.manifest.read_bytes(), before)

    def metadata(self):
        packages = [
            {"name": name, "id": name, "source": None,
             "manifest_path": str(self.core / "crates" / name / "Cargo.toml")}
            for name in prep.LOCAL_PACKAGES
        ]
        packages.append({
            "name": prep.WORKER, "id": prep.WORKER, "source": None,
            "manifest_path": str(self.modules / "components/session-storage-module/Cargo.toml"),
        })
        return {
            "version": 1, "workspace_root": str(self.modules), "target_directory": str(self.root / "target-modules"),
            "build_directory": str(self.root / "target-modules"), "workspace_members": [prep.WORKER],
            "packages": packages, "resolve": {"nodes": [{"id": p["id"], "features": ["private-record-store"]
                if p["id"] == prep.WORKER else []} for p in packages]},
        }

    def verify(self, metadata):
        doc = self.root / "meta.json"
        doc.write_text(json.dumps(metadata))
        return self.helper("--verify-metadata", doc)

    def test_read_only_then_exact_redirect_and_guarded_retry(self):
        self.assertEqual(self.helper()[1]["state"], "preflight-only")
        self.assertEqual(self.manifest.read_bytes(), self.original)
        rc, doc = self.helper("--apply")
        self.assertEqual(rc, 0)
        self.assertEqual(doc["state"], "prepared")
        self.assertIn("--offline", doc["offline_metadata_command"])
        self.assertEqual(len({doc["target_core"], doc["target_modules"]}), 2)
        self.assertEqual(git(self.modules, "write-tree"), self.mt)
        self.assertEqual(git(self.modules, "diff", "--name-only"), "Cargo.toml")
        dependencies = tomllib.loads(self.manifest.read_text())["workspace"]["dependencies"]
        for name in prep.PINS:
            self.assertEqual(dependencies[name]["path"], str(self.core / "crates" / name))
            self.assertNotIn("git", dependencies[name])
        self.assertIs(dependencies["proteus-module-sdk"]["default-features"], False)
        self.verify_refused_unchanged("unstaged bytes differ")

    def test_staged_drift_refused(self):
        (self.modules / "script.sh").write_text("index change\n")
        git(self.modules, "add", "script.sh")
        self.verify_refused_unchanged("index differs")

    def test_unstaged_drift_refused_even_with_assume_unchanged(self):
        git(self.core, "update-index", "--assume-unchanged", "Cargo.toml")
        (self.core / "Cargo.toml").write_text("[workspace]\n# local change\n")
        self.assertFalse(git(self.core, "diff", "--name-only"))
        self.verify_refused_unchanged("unstaged bytes differ")

    def test_untracked_ignored_refused(self):
        (self.modules / "ignored").write_text("invisible to normal Git status")
        self.verify_refused_unchanged("untracked")

    def test_symlink_and_mode_drift_refused(self):
        path = self.modules / "script.sh"
        path.chmod(0o644)
        self.verify_refused_unchanged("file mode differs")
        path.unlink()
        path.symlink_to(self.core / "Cargo.toml")
        self.verify_refused_unchanged("linked")

    def test_target_dir_must_not_preexist(self):
        (self.root / "target-modules").mkdir()
        self.verify_refused_unchanged("target paths must be unused")

    def test_override_index_env_is_ignored(self):
        with patch.dict(os.environ, {"GIT_INDEX_FILE": str(self.root / "foreign")}, clear=False):
            self.assertEqual(self.helper()[0], 0)

    def test_metadata_resolution_and_expected_lock_refresh(self):
        self.assertEqual(self.helper("--apply")[0], 0)
        (self.modules / "Cargo.lock").write_text("# expected generated lock\n")
        self.assertEqual(self.verify(self.metadata())[1]["state"], "metadata-verified")
        d = self.metadata()
        d["packages"][0]["source"] = "git+unexpected"
        self.assertIn("exactly one resolved local instance", self.verify(d)[1])
        d = self.metadata()
        d["packages"].append(dict(d["packages"][0]))
        self.assertIn("exactly one resolved local instance", self.verify(d)[1])
        d = self.metadata()
        d["resolve"]["nodes"][-1]["features"] = []
        self.assertIn("with private-record-store", self.verify(d)[1])
        d = self.metadata()
        d["target_directory"] = str(self.root / "target-core")
        self.assertIn("target directory", self.verify(d)[1])

    def test_metadata_cannot_cover_changed_checkout(self):
        self.assertEqual(self.helper("--apply")[0], 0)
        self.manifest.write_bytes(self.manifest.read_bytes() + b"\n# changed\n")
        self.assertIn("redirect differs", self.verify(self.metadata())[1])


if __name__ == "__main__":
    unittest.main()
