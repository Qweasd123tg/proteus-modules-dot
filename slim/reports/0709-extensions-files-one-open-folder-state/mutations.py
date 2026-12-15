"""Each compile must succeed; targeted differences must then change output."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

report = Path(__file__).resolve().parent
tree, work = map(Path, sys.argv[1:])
original = tree / "packages/files/src"
parent = work / "tree/packages/files/src"
parent.mkdir(parents=True, exist_ok=True)
for name in ("tree.rs", "paths.rs"):
    shutil.copyfile(original / name, parent / name)
source = (original / "tree.rs").read_text()

mutants = [
 ("never-mount-next", "remaining > 0", "remaining > 32"),
 ("ignore-boundary", "remaining > 0", "true"),
 ("forget-no-longer-open", "self.expanded.retain(|open, _| {", "self.expanded.retain(|open, _| { return true;"),
 ("overwrite-existing-on-rename", "self.mark_open(destination);", "self.expanded.insert(destination, None);"),
 ("treat-empty-rename-as-no-op", "if from.is_empty() {", "if from.is_empty() && false {"),
 ("keep-after-collapse", "Self::cancel_folds(&mut self.expanded, head);", "let _ = head;"),
 ("run-past-subtree", "if !key.starts_with(&prefix) {", "if false && !key.starts_with(&prefix) {"),
 ("ignore-cold-carry", "self.expanded.insert(path, Some(remaining));", "self.expanded.insert(path, None);"),
 ("erase-on-open", "self.expanded.entry(path).or_default();", "self.expanded.insert(path, None);"),
]
env = dict(os.environ, OUT=str(work / "run"))
env.pop("HARNESS", None)
def exercise(text):
    (parent / "tree.rs").write_text(text)
    result = subprocess.run(["bash", str(report / "probe.sh"), str(work / "tree")],
                            env=env, capture_output=True, text=True, check=False)
    assert "error[E" not in result.stderr, result.stderr
    if result.returncode:
        assert "panicked at" in result.stderr, result.stderr
        return "assertion"
    return result.stdout.split()[0]
reference = exercise(source)
for name, before, after in mutants:
    assert source.count(before) == 1, (name, source.count(before))
    got = exercise(source.replace(before, after))
    assert got != reference, name
    print(name, "caught", got[:16], flush=True)
