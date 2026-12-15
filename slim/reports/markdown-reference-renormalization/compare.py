#!/usr/bin/env python3
"""Compare an independent markdown 1.0.0 oracle with real Proteus workers."""
import hashlib, json, subprocess, sys

HELLO={"type":"hello","protocol":1,"workspace":"/fixture",
       "features":["surfaces.content.v1","widgets.rich_text.v1",
                   "widgets.rich_text.inlines.v1","widgets.content.v1","widgets.code_embedded.v1"]}

def encode(obj):
    return (json.dumps(obj,separators=(",",":"))+"\n").encode()

def source_oracle(program):
    data=subprocess.run([program],capture_output=True,text=True,check=True).stdout.splitlines()
    assert len(data)==72
    for row in data:
        text,identifier,whole,header,fenced=row.split("\t")
        yield json.loads(text),json.loads(identifier),whole,header,int(fenced)

def feed(exe, cases):
    frames=bytearray(encode(HELLO))
    for index,(source,*_) in enumerate(cases,1):
        for view in ["warm","fresh"]:
            base={"context":view,"view":view,"session_dir":"/"+view}
            content={"language":"text/markdown","source":source,
                     "source_revision":index,"context":{"languages":[]}}
            frames += encode(dict(base,type="render",surface="content",content=content))
            if view=="fresh":
                frames += encode(dict(base,type="close"))
    result=subprocess.run([exe],input=frames,capture_output=True,check=True,timeout=30)
    assert not result.stderr
    rows=[json.loads(s) for s in result.stdout.splitlines()]
    assert len(rows)==2*len(cases)
    matches=[]
    for i,(warm,cold) in enumerate(zip(rows[::2],rows[1::2]),1):
        assert warm["view"]=="warm" and cold["view"]=="fresh"
        assert warm["source_revision"]==cold["source_revision"]==i and warm["root"]==cold["root"]
        html=warm["root"]["children"][-1]["html"]
        matches.append("".join(c for c in "ABCDEFGHIJKL" if f'<a href="https://example.org/x">{c}</a>' in html))
    return result.stdout,matches

assert len(sys.argv)>=3,"compare.py marker /path/to/markdown-render [other workers...]"
cases=list(source_oracle(sys.argv[1]))
baseline,linked=feed(sys.argv[2],cases)
for worker in sys.argv[3:]:
    assert feed(worker,cases)==(baseline,linked)
different=[0,0]
for i,((src,ident,direct,rebuilt,fenced),real) in enumerate(zip(cases,linked)):
    if i < 24:
        print(i+1,repr(src.split(": ",1)[0]),repr(ident),fenced,direct,rebuilt,real)
    different[fenced]+=direct!=real
    assert real==rebuilt,(i,direct,rebuilt,real)
print("workers",len(sys.argv)-2,"rows",len(cases),"changed_vs_direct",different)
print(len(baseline),hashlib.sha256(baseline).hexdigest())

assert different == [12,12]
witnesses = [
    ("[red green blue]: https://example.org/x\n\n"+gap+"[F][red green blue] [I][redgreenblue]",)
    for gap in ("", "~~~txt\nX\n~~~\n\n")
]
for exe in sys.argv[2:]:
    assert feed(exe,witnesses)[1] == ["FI","I"]
print("minimal without/with fence", "FI", "I")
