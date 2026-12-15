"""Run separate negative controls only on a temporary copy of a patched tree."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HEADER = "canonical_header_discards_prose"
BOUNDARY = "several_new_fences_retain_only"
CASES = [
 ("stale_equal_length","render","text[keep..] != tail","text[keep..].len() != tail.len()",HEADER),
 ("drop_verified_prefix","render","if keep == 0 {","if keep < usize::MAX {",HEADER),
 ("keep_shadowed_tail","render","text.truncate(keep);","",HEADER),
 ("retain_large_reservation","render","self.text.shrink_to_fit();","",HEADER),
 ("retain_previous_prose","render","self.text.truncate(self.header_len);\n        self.text.shrink_to_fit();","self.text.shrink_to_fit();",HEADER),
 ("overwrite_previous_cut","render","prefix.definition_bytes += parsed","prefix.definition_bytes = parsed",BOUNDARY),
 ("off_by_one","render",".map_or(0, |(_, bytes)| *bytes);",".map_or(0, |(_, bytes)| *bytes + 1);",BOUNDARY),
 ("accept_unverified","render","*end <= prefix.bytes - boundary","*end <= usize::MAX",BOUNDARY),
 ("use_raw_offset","references","(position.end.offset, line.len())","(position.end.offset, position.end.offset)",BOUNDARY),
 ("omit_title","references","if let Some(title) = &definition.title","if let Some(title) = definition.title.as_ref().filter(|_| false)","references_preserve_first_definition"),
 ("omit_canonical_marker","references",'line.push_str("]: <");','line.push_str("]: ");',HEADER),
]

with tempfile.TemporaryDirectory() as tmp:
    dest=Path(tmp)/"src"
    shutil.copytree(sys.argv[1],dest,ignore=shutil.ignore_patterns("target",".git"))
    sources=dest/"packages/markdown-render/src"
    for p in [dest/"sdk/src",sources]:
        for fp in p.rglob("*.rs"): fp.touch()
    for case,file,before,after,needle in CASES+[("control","render","", "",HEADER)]:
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
