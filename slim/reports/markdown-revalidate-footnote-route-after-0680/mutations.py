"""Reject incorrect cache keys and cuts inside disposable copies of the fixed stack."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

CUT = "removing_the_last_footnote_restores"
TAIL = "only_deferred_cuts_in_the_verified_prefix"
CASES = [
 ("forget_cut","fences","deferred_cut = Some(cut);","deferred_cut = None;",CUT),
 ("stop_watching","fences","section_budget == 0 && deferred_cut.is_none()","false",CUT),
 ("exclusive_threshold","fences","cut.saturating_sub(start) >= PROSE_SECTION_BYTES","cut.saturating_sub(start) > PROSE_SECTION_BYTES",CUT),
 ("ignore_cut","render","!prefix.deferred_cut","true",CUT),
 ("forget_previous_cut","render","prefix.deferred_cut |=","prefix.deferred_cut =",TAIL),
 ("count_tail","render","cut < prefix.bytes - boundary","cut < usize::MAX",TAIL),
 ("discard_all","render","prefix.deferred_cut |= budget == 0","prefix.deferred_cut |= budget == 0 || false",TAIL),
 ("no_recombine","render","prefix.prose_sections == 0","true","footnotes_recombine_prose_before_resolving_links"),
]
with tempfile.TemporaryDirectory() as tmp:
    dest=Path(tmp)/"src"
    shutil.copytree(sys.argv[1],dest,ignore=shutil.ignore_patterns("target",".git"))
    sources=dest/"packages/markdown-render/src"
    for p in [dest/"sdk/src",sources]:
        for fp in p.rglob("*.rs"): fp.touch()
    for case,file,before,after,needle in CASES+[("control","render","", "",CUT)]:
        path=sources/(file+".rs")
        original=path.read_text()
        if case!="control":
            assert original.count(before)==1,case
            path.write_text(original.replace(before,after))
        try:
            cmd=["cargo","test","--locked","--offline","-j2","-p","extension-markdown-render",
                 "--bin","markdown-render",needle]
            run=subprocess.run(cmd,cwd=dest,capture_output=True,timeout=120,env=dict(os.environ,RUST_TEST_THREADS="1"))
            if case=="control":
                assert not run.returncode and b"1 passed" in run.stdout,(case,run.stdout[-500:],run.stderr[-500:])
                print(case,"passed",flush=True)
            else:
                assert run.returncode and b"1 failed;" in run.stdout and needle.encode() in run.stdout,(case,run.stdout[-500:],run.stderr[-500:])
                print(case,"caught",flush=True)
        finally:
            if case!="control": path.write_text(original)
