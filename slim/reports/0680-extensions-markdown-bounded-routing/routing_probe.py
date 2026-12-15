"""Compare prefix state, widget identities and selected cuts on temporary source copies."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from wire_probe import sequences

SOURCE = r'''
#[test]
fn arch148_route_probe() {
    use std::io::Write;
    let mut trace = std::io::BufWriter::new(std::fs::File::create(std::env::var("TRACE148").unwrap()).unwrap());
    let data = std::fs::read(std::env::var("INPUT148").unwrap()).unwrap();
    let seqs: Vec<Vec<(String,Vec<String>)>> = serde_json::from_slice(&data).unwrap();
    for (i,seq) in seqs.into_iter().enumerate() {
        let mut doc=Document::default();
        for (n,(source,langs)) in seq.into_iter().enumerate() {
            let old: Vec<_> = doc.segments.iter().filter_map(Segment::node).cloned().collect();
            doc.render_shared(&source,langs.iter().map(String::as_str)).unwrap();
            let ids: Vec<_>=doc.segments.iter().map(|segment| match segment {
                Segment::Prose{id,..}=>id.widget_id(),
                Segment::Widget(w)=>w["id"].as_str().unwrap().into()
            }).collect();
            let parts: Vec<_>= doc.segments.iter().filter_map(Segment::node)
                    .map(|new| old.iter().position(|prev| Arc::ptr_eq(prev,new))).collect();
            let p=&doc.prefix;
            assert!(p.prose_sections<=128);
            writeln!(&mut trace,"{}",json!([i,n,doc.parsed_bytes,p.bytes,p.hash,p.segments,
                    p.blocks,p.inside_prose,p.prose_sections,ids,parts])).unwrap();
        }
    }
    let mut out = std::fs::File::create(std::env::var("SIZE148").unwrap()).unwrap();
    for (label,text) in [
        ("tiny", "a\n\n".repeat(512)),
        ("one", "a\n\n".repeat(513)),
        ("eight", "a\n\n".repeat(4097)),
        ("dense", "a\n\n".repeat(16385)),
        ("ceiling", ("z".repeat(1534)+"\n\n").repeat(260)),
    ] {
        let parsed=fences::parse(&text,ARGUMENT,&RenderLanguages::new(&[]),false);
        let cuts=&parsed.prose_breaks;
        assert!(parsed.blocks.is_empty());
        let wanted=(text.len()-1)/1536;
        let actual=(1..=wanted.min(128)).map(|i|i*1536).collect::<Vec<_>>();
        SELECT
        writeln!(&mut out,"{} {} {} {} {}",label,text.len(),cuts.len(),cuts.capacity()*std::mem::size_of::<usize>(),actual.len()).unwrap();
    }
}
'''

def check(tree):
    with tempfile.TemporaryDirectory() as tmp:
        dest=Path(tmp)/"src"
        shutil.copytree(tree,dest,ignore=shutil.ignore_patterns("target",".git"))
        src=dest/"packages/markdown-render/src/render.rs"
        changed="section_budget: usize" in (src.parent/"fences.rs").read_text()
        body=SOURCE.replace("ARGUMENT","128" if changed else "true")
        query="assert_eq!(*cuts,actual);" if changed else (
              "let mut start=0;let old:Vec<usize>=cuts.iter().copied().filter(|&n| "
              "if n-start>=1536 { start=n;true } else {false}).take(128).collect();assert_eq!(old,actual);")
        src.write_text(src.read_text()+body.replace("SELECT",query))
        fixture=Path(tmp)/"fixture"
        trace=Path(tmp)/"trace"
        sizes=Path(tmp)/"sizes"
        fixture.write_text(json.dumps(list(sequences()),ensure_ascii=False))
        env=dict(os.environ,TRACE148=str(trace),INPUT148=str(fixture),SIZE148=str(sizes),RUST_TEST_THREADS="1")
        for p in [dest/"sdk/src",src.parent]:
            for fp in p.rglob("*.rs"):
                fp.touch()
        run=subprocess.run(["cargo","test","--locked","--offline","-j2","-p","extension-markdown-render",
            "--bin","markdown-render","arch148_route_probe"],cwd=dest,env=env,capture_output=True,timeout=180)
        if run.returncode or b"1 passed;" not in run.stdout:
            raise RuntimeError(run.stdout[-1000:],run.stderr[-1000:])
        data=trace.read_bytes()
        rows=[json.loads(line) for line in data.splitlines()]
        kept=sum(1 for row in rows for n in row[-1] if n is not None)
        assert len(rows)==683 and max(row[8] for row in rows)==128
        print(Path(tree).name, len(rows), "updates",kept,"reused",hashlib.sha256(data).hexdigest(),flush=True)
        print(sizes.read_text(),end="",flush=True)
        return data

if __name__=="__main__":
    assert len(sys.argv)>=3
    values=[check(path) for path in sys.argv[1:]]
    assert len(set(values))==1
