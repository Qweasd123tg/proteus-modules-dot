"""Check only the exact retained-checkout formatter, not the full Core runtime."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

before, after, rustc, scratch = map(Path, sys.argv[1:])
assert scratch.parent.is_dir() and not scratch.exists() and not scratch.is_symlink()
for where in (scratch.parent, Path("/tmp")):
    assert shutil.disk_usage(where).free > (2**31 + 16*2**20)
locator = re.compile(r'format!\(\s*"\[worktree: \{\} \| branch: \{\}\]\\n[^"]+",\s*info.path.display\(\),\s*info.branch\s*\)')
body = []
for path in (before, after):
    fragment, = locator.findall(path.read_text())
    body.append(fragment)
source = '''use std::path::PathBuf;
struct Info { path: PathBuf, branch: String }
fn old(info: &Info) -> String { %s }
fn new(info: &Info) -> String { %s }
fn main() {
    let i = Info { path: PathBuf::from("/example/retained with spaces"), branch: "proteus/helper".into() };
    let before = old(&i);
    let after = new(&i);
    assert_eq!(before.lines().next(), after.lines().next());
    assert_eq!(after.lines().next(), Some("[worktree: /example/retained with spaces | branch: proteus/helper]"));
    assert!(before.contains("only on that branch"));
    assert!(after.contains("uncommitted changes are only in this worktree"));
    assert!(after.contains("commit what you want to keep before merging the branch or removing the worktree"));
}
''' % tuple(body)
scratch.mkdir(mode=0o700)
(scratch/"check.rs").write_text(source)
b = scratch.resolve()/"check"
subprocess.run([str(rustc.resolve()), "--edition=2024", "-Cdebuginfo=0",
                str(scratch.resolve()/"check.rs"), "-o", str(b)],timeout=20,check=True)
subprocess.run([str(b)],timeout=5,check=True)
print(json.dumps({"rust_formatter_checked":True,"worktree_path_and_branch_line_unchanged":True,
                  "distinguishes_uncommitted_worktree_from_branch_commits":True,
                  "full_core_built":False},indent=2))
