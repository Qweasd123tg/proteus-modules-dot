"""Negative controls on a temporary tree. Require test failure, not compile failure."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

CUT = "routes_only_eligible_sections"
TABLE = "prose_cut_revalidates_a_completed_table"
CASES = [
 ("lose_fence_end","fences","start = block.range.end;","",CUT),
 ("lose_previous_cut","fences","start = cut;","",CUT),
 ("exclude_exact_size","fences","cut.saturating_sub(start) >= PROSE_SECTION_BYTES","cut.saturating_sub(start) > PROSE_SECTION_BYTES",CUT),
 ("exceed_budget","fences","prose_breaks.len() < section_budget","prose_breaks.len() <= section_budget",CUT),
 ("drop_late_fences","fences","blocks.push(block);","if prose_breaks.len() < section_budget {blocks.push(block);}",CUT),
 ("forget_fallback_reset","render","if prefix.inside_prose && !parsed.prose_at_start {\n            prefix = Prefix::default();","if prefix.inside_prose && !parsed.prose_at_start {",TABLE),
 ("forget_prefix_reset","render","if !prefix_matches {","if false {","code_fence_line_edits_revalidate_claimed"),
 ("allow_footnote_breaks","render",'if source.contains("[^") {','if false {',"footnotes_recombine_prose_before_resolving_links"),
 ("skip_an_ordinal","fences","ordinal += 1;","ordinal += 2;","several_new_fences_retain_only_the_last_terminated_boundary"),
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
