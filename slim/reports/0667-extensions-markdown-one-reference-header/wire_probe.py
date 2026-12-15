"""Exercise a real markdown-render executable over stdin, requiring cold/warm parity."""
import hashlib
import itertools
import json
import subprocess
import sys

HELLO = {"type":"hello","protocol":1,"workspace":"/fixture",
         "features":["surfaces.content.v1","widgets.rich_text.v1",
                     "widgets.rich_text.inlines.v1","widgets.content.v1","widgets.code_embedded.v1"]}

def sequences():
    cut = ["~~~rust\nlet n = 42;\n~~~", "```mermaid\nA-->B\n```", "$$\nα+β\n$$",
           "Длинный абзац. " * 84, "```md\n[ref]: /not-an-entry\n```"]
    policies = [[], ["mermaid"], ["latex","mermaid","md"], ["tex","latex"]]
    for eol,marker,policy in itertools.product(["\n","\r","\r\n"], cut, policies):
        prefix = '[fixed]: /α "Книга"\n\nA [fixed] [ref] [late label] $x$\n\n'+marker+'\n\n'
        fixed = prefix+'[ref]: /one "A & B"\n\n'
        extended = fixed+'[ref]: /shadowed\n\n'+marker+'\n\n'
        full = extended+'> [late\n> label]: </two?b=c&x=y> "line\n> break"\n\n'
        changes = [prefix, fixed, fixed+'First [ref]', fixed.replace('/one','/two'),
                   fixed.replace('A & B','AA\nBB'), prefix, extended,
                   full, full+'Tail [ref] [late label]', full.replace('/two?', '/xyz?'),
                   full+'Tail [ref] [late label]\n\n'+marker, full+'Tail [ref] [late label]\n\n'+marker+'\n',
                   full+'Tail [ref] [late label]\n\n'+marker+'\n\n[ref]: /last\n',
                   full.replace('/one','/new').replace('/α','/β'), extended, fixed,
                   '[ref]: /new\n\n'+full+'[ref]', 'Plain text', 'x [ref]', fixed + '[ref] [fixed]',
                   prefix + '> [ref]: /link\n\n[ref]\n\n[^a]: [ref]\n\n[^a]', fixed + 'Tail.',
                   full, full, full+'[ref] $λ$', full+'[ref] $λ$\n']
        yield [(value.replace('\n',eol),policy if i not in (18,23) else ["mermaid","tex"]) for i,value in enumerate(changes)]
    for n in (1, 32, 257, 1024):
        rows = ''.join(f'[id{i}]: /book{i}?a=α&b=2 "Книга {i}"\n' for i in range(n))
        head = f'[id0] [id{n-1}]\n\n~~~rust\ntest\n~~~\n\n'
        yield [(head + suffix, []) for suffix in [rows,rows+'\nTail [id0]',
               rows.replace(f'/book{n-1}?','/changed?'),rows[:len(rows)//3],rows,'',rows]]

def encode(message):
    return (json.dumps(message,ensure_ascii=False,separators=(',',':'))+'\n').encode()

def case(exe, seq):
    data = bytearray(encode(HELLO))
    for revision,(source,langs) in enumerate(seq,1):
        for view in ["warm","cold"]:
            common = {"context":"scope-"+view,"view":view,"session_dir":"/session-"+view}
            data += encode(dict(common,type="render",surface="content",
                                content=dict(language="text/markdown",source=source,
                                             source_revision=revision,context=dict(languages=langs))))
            if view == "cold":
                data += encode(dict(common,type="close"))
    cp = subprocess.run([exe],input=data,capture_output=True,timeout=40,check=True)
    assert not cp.stderr,cp.stderr[:400]
    replies=[json.loads(s) for s in cp.stdout.splitlines()]
    assert len(replies)==len(seq)*2,(len(seq),len(replies))
    for revision,(warm,cold) in enumerate(zip(replies[::2],replies[1::2]),1):
        for name,message in (("warm",warm),("cold",cold)):
            assert message["type"]=="view" and message["view"]==name and message["source_revision"]==revision,message
            assert message["session_dir"]=="/session-"+name
        assert warm["root"]==cold["root"],(revision,seq[revision-1][0][:80],str(warm)[:240],str(cold)[:240])
    return cp.stdout

if __name__=="__main__":
    summary=hashlib.sha256()
    nrows=nbytes=0
    for number,seq in enumerate(sequences(),1):
        result=case(sys.argv[1],seq)
        for exe in sys.argv[2:]:
            assert case(exe,seq)==result,(number,exe)
        summary.update(result)
        nrows+=len(seq)
        nbytes+=len(result)
    print(f"{number} sequences / {nrows} updates + {nrows} fresh / {nbytes} bytes per build / sha256 {summary.hexdigest()}")
