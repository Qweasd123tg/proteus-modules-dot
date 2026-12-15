#!/usr/bin/env python3
"""Run on a patched checkout; only a throwaway copy is changed. No external calls."""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path
probe = Path(__file__).resolve().with_name("probe.py")
changes = {
    "retry-hidden": ('=> Reading::Retrying,', '=> Reading::Empty("Загрузка…"),'),
    "first-always-shown": ('None => Reading::Empty("Загрузка…"),','None => Reading::Retrying,'),
    "retry-button-during-fetch": ('let retry = matches!(reading, Reading::Failed(_));','let retry = !matches!(reading, Reading::Empty(_));'),
    "hide-errors": ('let hide = matches!(reading, Reading::Empty(_))','let hide = !matches!(reading, Reading::Retrying)'),
    "replace-stale": ('Some(Ok(snapshot)) => Reading::Ready(snapshot),','Some(Ok(_)) if self.request.is_some() => Reading::Retrying,\n            Some(Ok(snapshot)) => Reading::Ready(snapshot),'),
    "replay-after-success": ('&& matches!(self.reading(), Reading::Failed(_))','&& matches!(self.reading(), Reading::Failed(_) | Reading::Ready(_))'),
    "null-as-first": ('Reading::Empty("Провайдер не сообщает лимиты.")','Reading::Empty("Загрузка…")'),
}
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)/"tree"
    shutil.copytree(Path(sys.argv[1]).resolve(),root,ignore=shutil.ignore_patterns(".git","target","build"))
    path=root/"packages/quota/src/main.rs"
    source=path.read_text()
    target=Path(os.environ.get("CARGO_TARGET_DIR", root/"target")).resolve()
    for name, (old,new) in [*changes.items(),("control",("enum Reading","enum Reading"))]:
        assert source.count(old)==1,(name,old)
        path.write_text(source.replace(old,new))
        subprocess.run(["cargo","build","-q","--locked","--offline","-p","extension-quota","--target-dir",str(target)], cwd=root,check=True)
        result=subprocess.run([sys.executable,"-B",str(probe),str(target/"debug/quota"),str(root/"packages/quota/extension.json")],capture_output=True)
        if name=="control":
            assert result.returncode==0 and len(result.stdout.splitlines())==20,result.stderr
        else:
            assert result.returncode!=0 and b"AssertionError" in result.stderr, (name,result.stderr)
        print(name,len(result.stdout.splitlines()),"ok",flush=True)
