"""Instrument isolated source copies, compare reusable parts and heap capacities."""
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
fn arch146_header_probe() {
    use std::io::Write;
    let mut trace = std::io::BufWriter::new(std::fs::File::create(std::env::var("TRACE146").unwrap()).unwrap());
    let data = std::fs::read(std::env::var("INPUT146").unwrap()).unwrap();
    let seqs: Vec<Vec<(String,Vec<String>)>> = serde_json::from_slice(&data).unwrap();
    let snapshot = |d: &Document| { CAPACITY };
    for (i,seq) in seqs.into_iter().enumerate() {
        let mut doc=Document::default();
        for (n,(source,langs)) in seq.into_iter().enumerate() {
            let old: Vec<_> = doc.segments.iter().filter_map(Segment::node).cloned().collect();
            let root=doc.render(&source,&langs).unwrap();
            let (header,kept,cap,owners) = snapshot(&doc);
            let parts: Vec<_>= doc.segments.iter().filter_map(Segment::node)
                    .map(|new| old.iter().position(|prev| Arc::ptr_eq(prev,new))).collect();
            let p=&doc.prefix;
            assert!(header.is_char_boundary(kept));
            writeln!(&mut trace,"{}",json!([i,n,doc.parsed_bytes,p.bytes,p.hash,p.segments,
                    p.blocks,p.inside_prose,p.prose_sections,header,kept,parts,root,cap,owners])).unwrap();
        }
    }
}
'''
BEFORE = r'''
    let mut text=String::new();
    let mut kept=0;
    let mut capacity = d.definitions.capacity()*std::mem::size_of::<String>();
    for (i,def) in d.definitions.iter().enumerate() {
        assert!(!def.contains('\n'));
        text.push_str(def);
        text.push('\n');
        if i < d.prefix.definitions { kept=text.len(); }
        capacity+=def.capacity();
    }
    (text,kept,capacity,d.definitions.len()+usize::from(d.definitions.capacity()!=0))
'''
AFTER = r'''
    (d.definitions.clone(), d.prefix.definition_bytes, d.definitions.capacity(),
      usize::from(d.definitions.capacity()!=0))
'''

def check(tree):
    with tempfile.TemporaryDirectory() as tmp:
        dest=Path(tmp)/"src"
        shutil.copytree(tree,dest,ignore=shutil.ignore_patterns("target",".git"))
        src=dest/"packages/markdown-render/src/render.rs"
        code=src.read_text()
        src.write_text(code+SOURCE.replace("CAPACITY",AFTER if "definition_bytes: usize" in code else BEFORE))
        fixture=Path(tmp)/"fixture"
        trace=Path(tmp)/"trace"
        fixture.write_text(json.dumps(list(sequences()),ensure_ascii=False))
        env=dict(os.environ,TRACE146=str(trace),INPUT146=str(fixture),RUST_TEST_THREADS="1")
        for p in [dest/"sdk/src",dest/"packages/markdown-render/src"]:
            for fp in p.rglob("*.rs"):
                fp.touch()
        run=subprocess.run(["cargo","test","--locked","--offline","-j2","-p","extension-markdown-render",
            "--bin","markdown-render","arch146_header_probe"],cwd=dest,env=env,capture_output=True,timeout=180)
        if run.returncode or b"1 passed;" not in run.stdout:
            raise RuntimeError(run.stdout[-1000:],run.stderr[-1000:])
        digest = hashlib.sha256()
        kept=frames=0
        for line in trace.read_text().splitlines():
            row=json.loads(line)
            i,n=row[:2]
            frames+=1
            kept+=sum(j is not None for j in row[11])
            digest.update((json.dumps(row[:-2],ensure_ascii=False,separators=(",",":"))+"\n").encode())
            if i>=60 and n in [0,5]:
                print(Path(tree).name,"seq",i,"update",n,"lines",row[9].count("\n"),
                      "header",len(row[9].encode()),"reserved",row[-2],"buffers",row[-1],flush=True)
        print(Path(tree).name,"frames",frames,"reused",kept,"sha256",digest.hexdigest(),flush=True)
        return digest.hexdigest()

if __name__=="__main__":
    values=[check(path) for path in sys.argv[1:]]
    assert len(set(values))==1
