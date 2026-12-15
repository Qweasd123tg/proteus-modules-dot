"""Negative controls. Only an actual failure of the target test counts as detected."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

CUT="nested_definitions_follow_the_last_committed_cut"
DEFS="several_new_fences_retain_only_the_last_terminated_boundary"
CASES=[
 ("skip_nested","references","append(child, line);","let _=child;",CUT),
 ("retain_chars_not_bytes","fences","self.definitions.len();","self.definitions.chars().count();",CUT),
 ("forget_prose","fences","parsed.retain_through(cut);","",CUT),
 ("retain_eof","fences","&& matches!(text.as_bytes().get(start), Some(b'\\r' | b'\\n'))","",CUT),
 ("ignore_child","fences","Body::ClosedCode(_) | Body::Child(_)","Body::ClosedCode(_)",CUT),
 ("forget_later_cut","fences","self.retained_end = end;","if self.retained_end != 0 { return; } self.retained_end = end;",CUT),
 ("replace_previous_header","render","prefix.definition_bytes += parsed.retained_definitions;","prefix.definition_bytes = parsed.retained_definitions;",DEFS),
 ("relative_not_absolute","render","block.range.end == parsed.retained_end","end == parsed.retained_end",DEFS),
]
with tempfile.TemporaryDirectory() as tmp:
    dest=Path(tmp)/"src"
    shutil.copytree(sys.argv[1],dest,symlinks=True,ignore=shutil.ignore_patterns("target",".git"))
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
