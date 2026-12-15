"""Build local Files binaries with one deliberately altered preview rule each.

No SDK or repository changes, credentials, network services or actual file writes
besides disposable build outputs. wire.py supplies guard assertions and a local
mock for all workspace reads.
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent

MUTATIONS=[
    (
        "reuse-file-key-for-an-opaque-mode",
        "            Self::Other(key) => key,",
        '            Self::Other(_) => "file",',
        "empty-mode-is-still-a-bucket",
    ),
    (
        "select-file-endpoint-for-diff",
        '            Self::Diff => ("/workspace/diff", "patch"),',
        '            Self::Diff => ("/workspace/file", "patch"),',
        "diff-selects-patch",
    ),
    (
        "read-text-field-of-a-diff-reply",
        '            Self::Diff => ("/workspace/diff", "patch"),',
        '            Self::Diff => ("/workspace/diff", "text"),',
        "diff-selects-patch",
    ),
    (
        "do-not-share-source-on-return-to-preview",
        "            Self::File => Some(Self::Source),",
        "            Self::File => None,",
        "file-switch-reuses-source-not-opaque",
    ),
    (
        "treat-an-opaque-label-as-builtin-source",
        "            Self::Other(_) => return None,",
        "            Self::Other(_) => Mode::Source,",
        "opaque-first-distinct-bucket",
    ),
    (
        "render-source-mode-as-markdown",
        '    if language == "markdown" && mode != Mode::Source {',
        '    if language == "markdown" {',
        "source-local-same-bytes",
    ),
]

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("source",type=Path,help="full stack edited packages/files/src")
    ap.add_argument("sdk",type=lambda p:Path(p).resolve(),help="compiled native SDK rlib with http-api")
    ap.add_argument("serde_json",type=lambda p:Path(p).resolve(),help="compiled serde_json rlib")
    ap.add_argument("target",type=lambda p:Path(p).resolve(),help="Cargo target")
    args=ap.parse_args()
    deps=sorted({f.parent for suffix in ("*.rlib","*.rmeta","*.so")
                 for f in args.target.rglob(suffix)})
    with tempfile.TemporaryDirectory(prefix="files-mode-mutations-") as directory:
        scratch=Path(directory)
        for p in args.source.glob("*.rs"):
            scratch.joinpath(p.name).write_bytes(p.read_bytes())
        document=scratch/"document.rs"
        baseline=document.read_text()
        exe=scratch/"files"
        command=[os.environ.get("RUSTC","rustc"),"--edition=2024","--crate-name=files",
                 "-Cdebuginfo=0","-Cstrip=debuginfo", "--extern",f"proteus_extension={args.sdk}",
                 "--extern",f"serde_json={args.serde_json}",
                 *[flag for d in deps for flag in ("-L",f"dependency={d}")],
                 str(scratch/"main.rs"),"-o",str(exe)]
        trace=scratch/"trace.ndjson"
        def build_run():
            subprocess.run(command,check=True,capture_output=True,text=True)
            return subprocess.run([sys.executable,"-B",HERE/"wire.py",exe,trace],
                                  capture_output=True,text=True,timeout=15)
        control=build_run()
        assert control.returncode==0,control.stderr
        print(control.stdout.strip(),flush=True)
        for name,old,new,stage in MUTATIONS:
            assert baseline.count(old)==1,name
            document.write_text(baseline.replace(old,new))
            run=build_run()
            expected=f"AssertionError: ('{stage}', "
            assert run.returncode!=0 and expected in run.stderr, (name,run.stderr)
            print(f"caught {name} in {stage}",flush=True)

if __name__=="__main__":
    main()
