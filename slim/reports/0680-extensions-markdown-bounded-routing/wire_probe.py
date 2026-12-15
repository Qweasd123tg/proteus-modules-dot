"""Stream actual Markdown workers and compare every byte with a freshly opened peer."""
import hashlib
import itertools
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HELLO = {"type":"hello","protocol":1,"workspace":"/fixture",
         "features":["surfaces.content.v1","widgets.rich_text.v1",
                     "widgets.rich_text.inlines.v1","widgets.content.v1","widgets.code_embedded.v1"]}

def sequences():
    fence = "~~~mermaid\nA-->B\n~~~"
    for eol, delta, insert in itertools.product(
            ["\n", "\r", "\r\n"], [-1, 0, 1],
            [fence, "$$\nx^2\n$$", "> ~~~mermaid\n> A-->B\n> ~~~", "    indented",
             "# Heading\n\n- first\n- second", "> [link]: /α"]):
        size = 1536 + delta - 2 * len(eol)
        first = "ж" * (size//2) + "a"*(size%2) + "\n\n"
        before = first + "Привет [link] и $x$\n\n" + insert + "\n\n"
        doc = before + first + "Tail"
        table = before + first + "| A | B |\n"
        values = [first + "T", before, doc, doc+"\n\n[link]: /α",
                  doc+"\n\n[link]: /β", table, table+"| - | - |\n| 1 | 2 |",
                  doc.replace("ж","b",1), doc+"\n\n[^f]: footnote\n\nsee [^f]",
                  doc+"\n\n$$\nnot closed", doc+"\n\n"+fence, doc]
        yield [(text.replace("\n",eol),["mermaid","latex"] if i!=10 else ["tex"])
               for i,text in enumerate(values)]
    for n in [511,512,513,4097]:
        text = "a\n\n" * n
        yield [(s,["mermaid"]) for s in [text, text+"B", text+fence+"\n\n"+text,
                                         text+fence+"\n\n"+text+"C", text+fence, text]]
    p = "p"*1534 + "\n\n"
    full = p*128
    yield [(s,["mermaid"]) for s in [
        p*126+"a",p*127+"a",full+"a",full+p+"a",full+p*3+"b",
        full+p*3+fence+"\n\n"+p*2+"a", full+p*3+fence+"\n\n"+p*3+"b",
        full+"| A |\n",full+"| A |\n|---|\n| B |",p*129+"a",p*127+"a"]]

def encode(message):
    return (json.dumps(message,ensure_ascii=False,separators=(',',':'))+'\n').encode()

def case(exe, seq):
    unequal=[]
    data = bytearray(encode(HELLO))
    for revision,(source,langs) in enumerate(seq,1):
        for view in ["warm","cold"]:
            common = {"context":"scope-"+view,"view":view,"session_dir":"/session-"+view}
            data += encode(dict(common,type="render",surface="content",
                                content=dict(language="text/markdown",source=source,
                                             source_revision=revision,context=dict(languages=langs))))
            if view == "cold":
                data += encode(dict(common,type="close"))
    cp = subprocess.run([exe],input=data,capture_output=True,timeout=120,check=True)
    assert not cp.stderr,cp.stderr[:400]
    replies=[json.loads(s) for s in cp.stdout.splitlines()]
    assert len(replies)==len(seq)*2,(len(seq),len(replies))
    for revision,(warm,cold) in enumerate(zip(replies[::2],replies[1::2]),1):
        for name,message in (("warm",warm),("cold",cold)):
            assert message["type"]=="view" and message["view"]==name and message["source_revision"]==revision,message
            assert message["session_dir"]=="/session-"+name
        if warm["root"]!=cold["root"]:
            unequal.append(revision)
    return cp.stdout,unequal

if __name__=="__main__":
    assert len(sys.argv)>=3
    summary=hashlib.sha256()
    nrows=nbytes=0
    with ThreadPoolExecutor(max_workers=2) as workers:
        for number,seq in enumerate(sequences(),1):
            outputs = workers.map(case, sys.argv[1:], itertools.repeat(seq))
            result,failed=next(outputs)
            expected = [10] if number in {7,8,13,14,25,26,31,32,43,44,49,50} else []
            assert failed==expected,(number,failed)
            if failed: print("warm!=fresh",number,failed,flush=True)
            for exe,data in zip(sys.argv[2:],outputs):
                assert data==(result,failed),(number,exe)
            summary.update(result)
            nrows+=len(seq)
            nbytes+=len(result)
            if number%10==0: print(number,"checked",flush=True)
    print(f"{number} sequences / {nrows} updates + {nrows} fresh / {nbytes} bytes per build / sha256 {summary.hexdigest()}")
