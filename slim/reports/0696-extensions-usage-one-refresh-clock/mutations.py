#!/usr/bin/env python3
"""Mutate a throwaway copy of the patched Usage worker, not the supplied checkout."""
from pathlib import Path
import os, shutil, subprocess, sys, tempfile

probe = Path(__file__).resolve().with_name("probe.py")
changes = {
    "drop-stale-while-pending": ("=> self.wake = None,", "=> { self.wake = None; self.totals = None; },"),
    "cache-miss-clears": ("if !snapshot.is_null() {", "if true {"),
    "retry-cut-short": ("if matches!(self.wake, Some(Wake::Fresh(_))) {", "if self.wake.is_some() {"),
    "retry-never-scheduled": ("Err(_) => self.wake = Some(Wake::Retry(Instant::now() + POLL))", "Err(_) => self.wake = None"),
    "empty-ledger-ignored": ("if !snapshot.is_null() {", 'if !snapshot.list("requests").is_empty() {'),
    "premature-reset": ("self.views.remove(view) && self.views.is_empty()", "self.views.remove(view)"),
    "no-last-release": ("self.reset(host, None);", "self.wake = None;"),
    "no-origin-reset": ("self.reset(host, origin);", "self.origin = origin.cloned();"),
}
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)/"tree"
    shutil.copytree(Path(sys.argv[1]).resolve(),root,symlinks=True,
                    ignore=shutil.ignore_patterns(".git","target","build"))
    path = root/"packages/usage/src/main.rs"
    source = path.read_text()
    target = Path(os.environ.get("CARGO_TARGET_DIR",root/"target")).resolve()
    for name,(old,new) in [*changes.items(),("control",("enum Wake","enum Wake"))]:
        assert source.count(old)==1,(name,old)
        path.write_text(source.replace(old,new))
        subprocess.run(["cargo","build","-q","--locked","--offline","-p","extension-usage",
                        "--target-dir",str(target)],cwd=root,check=True)
        result = subprocess.run([sys.executable,"-B",str(probe),str(target/"debug/usage"),
                       str(root/"packages/usage/extension.json")],capture_output=True,timeout=25)
        if name=="control":
            assert result.returncode==0 and len(result.stdout.splitlines())==15, result.stderr
        else:
            assert result.returncode!=0 and b"AssertionError" in result.stderr,(name,result.stderr)
        print(name,len(result.stdout.splitlines()),"ok",flush=True)
