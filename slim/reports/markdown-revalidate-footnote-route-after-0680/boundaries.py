"""Exercise the threshold, closed and nested blocks, repeated removal and formula counts."""
import itertools
import json
import sys
from equivalence import case,compare

def more():
    fence = "~~~mermaid\nA-->B\n~~~"
    note = " [^n]\n\n[^n]: Note"
    for eol,n,barrier in itertools.product(["\n","\r","\r\n"],[1535,1536,1537],
            [fence,"$$\nx^2\n$$","> ~~~mermaid\n> A-->B\n> ~~~","~~~rust\nnot closed"]):
        first = "a" * (n - 2*len(eol)) + "\n\n"
        doc = first + "Second\n\n" + barrier + "\n\nTail"
        values = [doc+note,doc+note+"!",doc,doc+"!",doc+note,doc,doc+"?"]
        yield [(text.replace("\n",eol),["mermaid","latex"]) for text in values]
    for eol,n in itertools.product(["\n","\r","\r\n"],[255,256,257]):
        before = ("$ab$ "*(n-1)).ljust(1536-2*len(eol),"x") + "\n\n$b$"
        doc = before + "\n\n" + fence + "\n\nTail"
        yield [(text.replace("\n",eol),["mermaid","latex"]) for text in [doc+note,doc,doc+note]]
    split = "x"*1534 + "\n\nnext"
    # Prefix reuse, a deferred cut in the newly retained tail, then one more
    # unrelated closed block. Old cut information must survive both appends.
    yield [(t,["mermaid"]) for t in [fence+"\n\nTail"+note,
           fence+"\n\n"+split+"\n\n"+fence+"\n\nTail"+note,
           fence+"\n\n"+split+"\n\n"+fence+"\n\n"+fence+"\n\nTail"+note,
           fence+"\n\n"+split+"\n\n"+fence+"\n\n"+fence+"\n\nTail"]]
    # A candidate only after the last retained block must not poison it.
    yield [(t,["mermaid"]) for t in [fence+"\n\n"+split+note, fence+"\n\n"+split]]

def expected(i):
    if i<=36:
        return [3,4,6,7] if (i-1)%4<2 and ((i-1)//4)%3>0 else []
    if i<=45: return [2]
    if i==46: return [4]
    return []

if __name__=="__main__":
    compare("boundaries", more(), expected)
    for i,seq in enumerate(more(),1):
        if not 37<=i<=45: continue
        n=255+(i-37)%3
        for group,exe in [("before",sys.argv[2]),("after",sys.argv[-1])]:
            output,_=case(exe,seq)
            pair = [json.loads(x)["root"]["children"] for x in output.splitlines()[2:4]]
            slots = [sum(len(node.get("inlines",[])) for node in tree) for tree in pair]
            assert slots==[min(256,n) if group=="before" else n,n],(i,group,slots)
            print(i,group,"slots",slots)
