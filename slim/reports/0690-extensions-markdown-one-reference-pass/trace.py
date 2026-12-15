"""Probe heading offsets, original prefix nodes and scratch capacities on temporary copies."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from worker import references

SOURCE=r"""
#[test]
fn arch150_references_probe() {
    use std::io::Write;
    use std::fmt::Write as _;
    let mut trace = std::io::BufWriter::new(std::fs::File::create(std::env::var("TRACE150").unwrap()).unwrap());
    let data = std::fs::read(std::env::var("INPUT150").unwrap()).unwrap();
    let seqs: Vec<Vec<(String,Vec<String>)>> = serde_json::from_slice(&data).unwrap();
    for (i,seq) in seqs.into_iter().enumerate() {
        let mut doc = Document::default();
        for (n,(source,langs)) in seq.into_iter().enumerate() {
            let old: Vec<_> = doc.segments.iter().filter_map(Segment::node).cloned().collect();
            doc.render_shared(&source,langs.iter().map(String::as_str)).unwrap();
            let parts: Vec<_> = doc.segments.iter().filter_map(Segment::node)
                    .map(|new| old.iter().position(|prev| Arc::ptr_eq(prev,new))).collect();
            let p=&doc.prefix;
            assert!(doc.definitions.is_char_boundary(p.definition_bytes));
            assert!(source.is_char_boundary(p.bytes));
            let policy=langs.iter().map(String::as_str).collect::<Vec<_>>();
            let parse=fences::parse(&source,[0,1,128][(i+n)%3],&RenderLanguages::new(&policy),false);
            let end=parse.blocks.iter()
                .filter(|b| !matches!(b.body,fences::Body::ParserCode(_))
                    && matches!(source.as_bytes().get(b.range.end),Some(b'\r'|b'\n')))
                .map(|b| b.range.end).chain(parse.prose_breaks.iter().copied()).max().unwrap_or(0);
            EXTRACT
            assert!(header.is_char_boundary(retained));
            writeln!(&mut trace,"{}",json!([i,n,doc.parsed_bytes,p.bytes,p.hash,p.segments,p.blocks,
                p.inside_prose,p.prose_sections,p.definition_bytes,doc.definitions,parts,
                parse.prose_breaks,end,retained,header])).unwrap();
        }
    }
    let mut size = std::fs::File::create(std::env::var("SIZE150").unwrap()).unwrap();
    for n in [0,1,4,17,129,513,4096] {
        let mut source=String::new();
        for i in 0..n {
            writeln!(source,"> [a{i}]: /γ{i}\n").unwrap();
            if i==n/2 {source.push_str("~~~rust\nx\n~~~\n\n");}
        }
        let parse=fences::parse(&source,128,&RenderLanguages::new(&[]),false);
        SIZE
        assert_eq!(header.lines().count(),n);
        writeln!(&mut size,"{} {} {} {} {}",n,header.len(),retained,aux,std::mem::size_of_val(&parse)).unwrap();
    }
}
"""
BEFORE="""
let retained=parse.definitions.ends.iter().take_while(|(e,_)|*e<=end)
    .last().map_or(0,|(_,bytes)|*bytes);
let header=&parse.definitions.text;
"""
AFTER="""
assert_eq!(end,parse.retained_end);
let retained=parse.retained_definitions;
let header=&parse.definitions;
"""
CAPACITY="""
let end=parse.blocks.last().map_or(0,|b|b.range.end);
"""
def check(tree):
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        src=d/"src"
        shutil.copytree(tree,src,symlinks=True,ignore=shutil.ignore_patterns("target",".git"))
        code=src/"packages/markdown-render/src/render.rs"
        updated="pub retained_definitions: usize" in (code.parent/"fences.rs").read_text()
        extract=AFTER if updated else BEFORE
        sizecode=CAPACITY+extract+("let aux=0usize;" if updated else
              "let aux=parse.definitions.ends.capacity()*std::mem::size_of::<(usize,usize)>();")
        code.write_text(code.read_text()+SOURCE.replace("EXTRACT",extract).replace("SIZE\n",sizecode+"\n"))
        for folder in (code.parent,src/"sdk/src"):
            for p in folder.rglob("*.rs"): p.touch()
        (d/"input").write_text(json.dumps(list(references()),ensure_ascii=False))
        env=dict(os.environ,TRACE150=str(d/"trace"),INPUT150=str(d/"input"),SIZE150=str(d/"size"),RUST_TEST_THREADS="1")
        run=subprocess.run(["cargo","test","--locked","--offline","-j2","-p","extension-markdown-render",
                          "--bin","markdown-render","arch150_references_probe"],
                          cwd=src,env=env,capture_output=True,timeout=180)
        if run.returncode or b"1 passed;" not in run.stdout:
            raise RuntimeError(run.stdout[-1100:],run.stderr[-1100:])
        trace=(d/"trace").read_bytes()
        samples=[json.loads(row) for row in trace.splitlines()]
        size=(d/"size").read_text()
        kept=sum(x is not None for row in samples for x in row[11])
        print(Path(tree).name,len(samples),"updates",kept,"reused",hashlib.sha256(trace).hexdigest(),flush=True)
        print(size,end="",flush=True)
        assert len(samples)==1824
        return trace,size

if __name__=="__main__":
    assert len(sys.argv)==9
    result=[check(t) for t in sys.argv[1:]]
    assert len({row[0] for row in result})==1
    assert result[0][1]==result[1][1] and result[2][1]==result[3][1]
    for old,new in zip(result[:4],result[4:],strict=True):
        for a,b in zip(old[1].splitlines(),new[1].splitlines(),strict=True):
            assert a.split()[:3]==b.split()[:3] and b.split()[3]=="0"
