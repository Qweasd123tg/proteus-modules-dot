"""Drive CR, LF and CRLF edits through the actual Markdown stdio entry."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import subprocess

EOL=["\n","\r","\r\n","\r\r\n","\n\r","\r\n\n",""]
SIMPLE=EOL[:3]
TICK=chr(96)
FENCE=TICK*3
FEATURES=[
    "widgets.rich_text.inlines.v1","surfaces.content.v1","widgets.rich_text.v1",
    "widgets.content.v1","widgets.code_embedded.v1","surfaces.preview.v1",
]

def raw(packet):
    return json.dumps(packet,ensure_ascii=False,separators=(",",":")).encode()+b"\n"

def nodes(root):
    yield root
    for child in root.get("children",[]):
        yield from nodes(child)

def generate():
    frames=[]
    expected=[]
    def render(view,source,*,language="text/markdown",languages=("mermaid","latex"),revision=1,
               child=None,surface="content"):
        packet={"type":"render","context":"fixture","session_dir":"/fixtures/eol",
                "surface":surface,"view":view}
        if surface=="content":
            packet["content"]={"language":language,"source":source,"source_revision":revision,
                               "context":{"languages":languages}}
        frames.append(packet)
        expected.append((view,revision if surface=="content" else None,child))
    def close(view):
        frames.append({"type":"close","view":view})

    paragraphs=["Я вижу сильный текст.", "🧭 A paragraph and **bold**.",
                "Text next to [ref]."]
    good=[FENCE,"   "+FENCE+" \t",TICK*4]
    closers=good+[TICK*2,"    "+FENCE,FENCE+"\u00a0",FENCE+"x"]
    for i,(opening,body_eol,closing) in enumerate(itertools.product(EOL,EOL,closers)):
        view=f"fence-{i}"
        marker=FENCE+"mermaid"
        payload="α --> 🧭"
        start="Begin before this."+"\n\n"
        versions=[marker, marker+opening+payload,
                  marker+opening+payload+body_eol+closing,
                  marker+opening+payload+body_eol+closing+opening+"Last",
                  start+marker+opening+payload+body_eol+closing+opening+"Last",
                  marker+opening+payload+body_eol+FENCE]
        for r,source in enumerate(versions,1):
            exact=(payload+body_eol if opening in SIMPLE and body_eol in SIMPLE and
                   (r==6 or (r==3 and closing in good)) else None)
            render(view,source,revision=r,child=exact)
        close(view)
    for i,(opening,tail,mark) in enumerate(itertools.product(SIMPLE,SIMPLE,["$$","~","~~~",TICK])):
        view=f"math-{i}"
        payload="a^2+b^2" if mark=="$$" else "αβ"
        source=mark+opening+payload+tail+mark
        for r,data in enumerate([source[:-1],source,source+"\r\n",source.replace(opening,"\r\n",1),
                                 "Outside:\r\n\r\n"+source+"\r\n\rTable"],1):
            render(view,data,revision=r)
        close(view)
    gaps=["\r\n","\r\n\r\n","\r\n \r\n","\r \n","\n\r","\n\u00a0\n",
          "\r\t\r\n","\r\n\t\r","\r\n \r\n\r\n","\n\t\r ","\r\n \t"]
    for i,(gap,para,n) in enumerate(itertools.product(gaps,paragraphs,[1490,1535,1540,1690])):
        view=f"prose-{i}"
        prefix="P"+"λ"*(n//4)+"a"*(n//2)
        text=prefix+gap+para
        header=("Header:\r\n\r\n[ref]: <https://example.invalid/path>\r\n\r\n")
        child="\r\n\r\n"+FENCE+"mermaid\rA --> B\r\n"+FENCE+"\r\n"
        variants=[text, text+"\r\n", text+"\r\n\r\n# Added",
                  text.replace(gap,"\r\n\r\n",1)+"\r\n\r\n# Added",
                  text.replace(gap,"\r\n",1)+"\r\n\r\n# Added",
                  header+text, text, text+child]
        for r,source in enumerate(variants,1):
            render(view,source,revision=r)
        render(view,text,language="text/plain",revision=9)
        render(view,text,revision=10)
        close(view)
    render("rebinding","",surface="preview")
    render("rebinding",FENCE+"mermaid\r\na --> b\r"+FENCE,revision=101,child="a --> b\r")
    render("rebinding","still a test\n\nnext",revision=102,language="text/plain")
    close("rebinding")
    render("rebinding",FENCE+"mermaid\na --> b\r\n"+FENCE,revision=103,child="a --> b\r\n")
    return frames,expected

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("binary",type=lambda p:Path(p).resolve())
    args=ap.parse_args()
    batch,expected=generate()
    hello={"type":"hello","protocol":1,"features":FEATURES}
    result=subprocess.run([args.binary],input=raw(hello)+b"".join(map(raw,batch)),
                          stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
    assert result.returncode==0 and not result.stderr,result.stderr
    responses=result.stdout.splitlines()
    assert len(responses)==len(expected),(len(responses),len(expected))
    checked=0
    for packet,(view,revision,child) in zip(responses,expected):
        value=json.loads(packet)
        assert (value["type"],value["view"],value.get("source_revision"))==("view",view,revision),value
        if child is not None:
            shown=[n.get("source") for n in nodes(value["root"]) if n["type"]=="content"]
            assert shown==[child],(view,revision,shown,child,value)
            checked+=1
    print(json.dumps({"frames":len(responses),"explicit_child_checks":checked,"inputs":len(batch),
                      "bytes":len(result.stdout),"sha256":hashlib.sha256(result.stdout).hexdigest()},
                     sort_keys=True))

if __name__=="__main__":
    main()
