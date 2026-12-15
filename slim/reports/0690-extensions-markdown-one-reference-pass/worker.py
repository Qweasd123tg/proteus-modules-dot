"""Feed identical render/close frames to the four source trees and both forms of one change."""
import hashlib
from concurrent.futures import ThreadPoolExecutor
import itertools
import sys
from pathlib import Path

def references():
    for eol,container,barrier in itertools.product(
            ["\n", "\r", "\r\n"],
            ["[a]: /Ω", "> [a]: /Ω", "> > [a]: /Ω", "- [a]: /Ω", "> - [a]: /Ω",
             "[a]: <https://example.test/x?x=1&z=2>\n  \"line 1\n  line 2\"",
             "> [late\n> label]: https://example.org/x", "[a]: /A\n[a]: /other",
             "\ufeff[a]: /Ω", "    [a]: /Ω", "~~not~~ [a]: /Ω"],
            ["~~~mermaid\nA-->B\n~~~", "$$\nA+B\n$$", "    indented", "> ~~~rust\n> code\n> ~~~"]):
        first = container+"\n\n[a] [b] [c] [late label]\n\n"+barrier
        mid = first+"\n\n> [b]: /β\n\n"+("я"*769)+"\n\n"
        second = mid+"Test [b] [c]\n\n"
        tail = second+"[c]: /c\n\n"
        finished = tail+"~~~rust\n[a]: /ignore\n~~~"
        rows = [first,first+"\r",first+"\n",mid+"next",second,tail,
                tail.replace("/c","/🧭"),finished,finished+"\n",finished+"\n\n[a] [b] [c]",
                finished+"!\n",second+"| A |\n| --- |\n| [b] |", first]
        yield [(s.replace("\n",eol),["mermaid","latex"]) for s in rows]
    for eol,n in itertools.product(["\n","\r","\r\n"],[0,1,4,17,129,513]):
        defs = "".join(f"> [a{i}]: /ц{i}\n\n" for i in range(n))
        prefix=defs+"~~~rust\nx\n~~~"
        suffix="\n\n[tail]: /end\n\n[a0] [a1] [tail]"
        stream = [defs,prefix,prefix+suffix,prefix+suffix.replace("/end","/next"),prefix,defs]
        yield [(s.replace("\n",eol),[]) for s in stream]

def run(name,stream,workers,case,stale=None):
    totals=[hashlib.sha256() for _ in range(2)]
    sizes=[0,0]
    counts=[0,0]
    pairs=0
    with ThreadPoolExecutor(max_workers=2) as pool:
        for i,seq in enumerate(stream,1):
            out=list(pool.map(case,workers,itertools.repeat(seq)))
            assert out[0]==out[1]==out[4]==out[5],("without fix",i)
            assert out[2]==out[3]==out[6]==out[7],("with fix",i)
            pairs+=len(seq)
            for j,(blob,bad) in enumerate((out[0],out[2])):
                totals[j].update(blob)
                sizes[j]+=len(blob)
                counts[j]+=len(bad)
                if bad: print(name,j,"pre-existing divergence",i,bad,flush=True)
                if stale is not None:
                    assert bad==([10] if not j and i in stale else []),(i,j,bad)
            if i%30==0: print(name,i,"done",flush=True)
    print(name,i,"sequences",pairs,"updates",counts,"warm/fresh divergences",flush=True)
    for j,digest in enumerate(totals):
        print(name,j,sizes[j],digest.hexdigest(),flush=True)
    return counts,[digest.hexdigest() for digest in totals]

if __name__ == "__main__":
    assert len(sys.argv)==10,"ARCH148-report base stack fixed stack-fixed base-new stack-new fixed-new stack-fixed-new"
    sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
    from wire_probe import case,sequences
    counts,hashes=run("legacy",sequences(),sys.argv[2:],case,{7,8,13,14,25,26,31,32,43,44,49,50})
    assert hashes==["cd6eb2aab96532e554f991d047855be36e53c6dfa8552574ad07b4e1ad5480e9","760f02a42195353bac4e528aaecc1f779592f4c6f0c68961957bde5895b993e3"]
    counts,hashes=run("references",references(),sys.argv[2:],case)
    assert counts==[0,0] and hashes==["eff796e9f01e88578877c3ada62ab74cc239d7a64baa7f48b31579877eff1768"]*2
