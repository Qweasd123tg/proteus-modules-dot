"""Compare two prepared reader executables; no model, filesystem state or network."""
import copy,json,subprocess,sys
from pathlib import Path
def compare(before, after):
    cases={}
    def run(name, mode, body=None, ok=True):
        inp=json.dumps(body,sort_keys=True).encode() if body is not None else b''
        outs=[subprocess.run([str(Path(p).resolve()),mode],input=inp,capture_output=True,timeout=5) for p in (before,after)]
        if not all((r.returncode==0)==ok for r in outs) or len(set((r.returncode,r.stdout,r.stderr) for r in outs))!=1:
            raise ValueError(f'{name}: unequal or unexpected result: {[(r.returncode,r.stdout,r.stderr) for r in outs]}')
        cases[name]='matched' if ok else 'both_rejected'; return json.loads(outs[0].stdout) if ok else None
    empty=run('empty','empty');basic=run('basic','basic');host=run('hosted','hosted')
    assert not empty['capabilities']['supports_tools'] and basic['capabilities']['supports_tools'] and not basic['capabilities']['supports_compaction']
    assert host['kind_names']==host['capabilities']['provider_hosted_tools']==['file_search','web_search']
    def body(cap): return {'adapter_id':'capabilities-example','capabilities':cap,'hosted_tools':[]}
    h=host['capabilities']; assert run('read-hosted','read',body(h))==host
    b=basic['capabilities']; assert run('read-basic','read',body(b))==basic
    e=empty['capabilities']; assert run('read-empty','read',body(e))==empty
    c=dict(b); del c['supports_compaction'];assert run('legacy-default','read',body(c))==basic
    c=dict(h); c['provider_hosted_tools']=['web_search','file_search','web_search']
    assert run('order-and-repeated-kind','read',body(c))['kind_names']==c['provider_hosted_tools']
    c=dict(h);c['max_input_tokens']=0;c['max_output_tokens']=4294967295
    assert run('u32-boundaries','read',body(c))['capabilities']==c
    for name,key,v in [('unknown-field','unrecognized', False),('unknown-kind','provider_hosted_tools',['not-a-kind']),('invalid-type','supports_tools','true'),('input-limit-overflow','max_input_tokens',4294967296)]:
        c=dict(h);c[key]=v;run(name,'read',body(c),False)
    c=dict(h);del c['supports_tools'];run('missing-required','read',body(c),False)
    return cases
if __name__=='__main__': print(json.dumps(compare(*sys.argv[1:]),indent=2,sort_keys=True))
