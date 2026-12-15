"""Run the same pure state contract on old and new representations."""
from pathlib import Path
import os
import shutil
import subprocess
import sys

report = Path(__file__).resolve().parent
target = Path(os.environ["CARGO_TARGET_DIR"]) / "debug"
compiled = os.environ.get("SDK")
if not compiled:
    compiled=next(target.rglob("libproteus_extension-98e32a3cc7ccf619.rlib"))
serde=next(target.rglob("libserde_json-*.rlib"))
links=sorted({str(path.parent) for ext in ("*.rlib","*.rmeta","*.so") for path in target.rglob(ext)})
out, source, *rest = map(Path,sys.argv[1:])
source = source / "packages/context/src"
out.mkdir(parents=True,exist_ok=True)
for part in ("view.rs","window.rs"):
    shutil.copyfile(source/part,out/part)
original=(source/"main.rs").read_text()
oracle=(report/"oracle.rs").read_text()
variants = (
r"""
    fn seed(origin: Option<String>, usage: String, root: Arc<Value>, at: Option<Instant>) -> PopupRead {
        PopupRead { origin, usage, use_compact_route:false, cached:Some(PopupRoot {root,retry_at:at}) }
    }
    fn set_compact(read: &mut PopupRead, value: bool) { read.use_compact_route = value; }
    fn is_compact(read: &PopupRead) -> bool { read.use_compact_route }
""",
r"""
    fn seed(origin: Option<String>, usage: String, root: Arc<Value>, at: Option<Instant>) -> PopupRead {
        let phase = match at {
            Some(at) => PopupPhase::Retry { compact:false, root, at },
            None => PopupPhase::Ready(root),
        };
        PopupRead { origin, usage, phase }
    }
    fn set_compact(read: &mut PopupRead, value: bool) {
        if let PopupPhase::Retry { compact, .. } = &mut read.phase { *compact = value; }
    }
    fn is_compact(read: &PopupRead) -> bool {
        matches!(read.phase, PopupPhase::Retry { compact:true, .. })
    }
""",
)
fragment = variants["enum PopupPhase" in original]
oracle = oracle.replace("    // The driver appends one representation adapter here.",fragment)
args=["rustc","--test","--edition=2024","-Awarnings",
      "--extern",f"proteus_extension={compiled}","--extern",f"serde_json={serde}",str(out/"main.rs"),"-o",str(out/"probe"),
      *[a for p in links for a in ("-L",f"dependency={p}")]]
def try_variant(name, src, expected):
    (out/"main.rs").write_text(src + oracle)
    subprocess.run(args,check=True)
    test=subprocess.run([str(out/"probe"),"oracle::","--test-threads=1"],
                        capture_output=True,text=True,check=False,timeout=5)
    if expected:
        assert test.returncode==0,(name,test.stdout,test.stderr)
        assert "3 passed" in test.stdout,test.stdout
    else:
        assert test.returncode==101 and "FAILED" in test.stdout,(name,test.stdout,test.stderr)
    print(name, "3 passed" if expected else "mutation caught", flush=True)

try_variant("control", original, True)
if rest:
    mutants=(
        ("stale-retry-route", "phase: PopupPhase::Retry { root, at, .. },", "phase: PopupPhase::Retry { compact: old, root, at },",
          "}) => PopupPhase::Retry { compact, root, at },","}) => PopupPhase::Retry { compact: old, root, at },"),
        ("renew-retry-clock", "}) => PopupPhase::Retry { compact, root, at },",
          "}) => PopupPhase::Retry { compact, root, at: at+Duration::from_secs(1) },"),
        ("erase-backoff-on-event", "if manual || self.retry_at().is_none()", "if true || manual || self.retry_at().is_none()"),
        ("carry-backoff-to-another-origin", ".filter(|read| read.origin.as_ref() == origin)", ".filter(|_| true)"),
        ("drop-sibling", "if self.popups.remove(view) && self.popups.is_empty()", "if self.popups.remove(view)"),
        ("ready-never-clears", "if manual || self.retry_at().is_none()", "if manual"),
    )
    for name,*pairs in mutants:
        edited=original
        for before,after in zip(pairs[::2],pairs[1::2]):
            assert edited.count(before)==1,(name,before)
            edited=edited.replace(before,after)
        try_variant(name, edited, False)
