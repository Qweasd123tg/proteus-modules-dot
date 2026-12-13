"""Summarize the four deterministic trace families. No contact with any service."""
from pathlib import Path
import hashlib, sys
from compare import compare, sample, result
def materials(before, after):
    compare(before, after)
    samples=[('diff','AB ',330),('resident_tail','AB ',12),('children','CHILD ',231),('large','AB ',1)]
    get_count=0
    accepted=0
    rejected=0
    for name, prefix, total in samples:
        trace=sample(before,name,prefix,total)
        assert trace==sample(after,name,prefix,total)
        child=name=='children'
        fields=[line.split(' ') for line in trace.decode().splitlines()]
        g=sum(int(cols[5 if child else 6]) for cols in fields)
        ok=sum(':SHA256:' in cols[7] for cols in fields)
        assert total-ok=={'diff':4,'children':11}.get(name,0)
        if name=='large':
            assert g==499 and fields[0][7]=='12466783:SHA256:236df673214db6295a6557577e33ca665759f4c5712e7781b38d24981361b6d5'
        if name=='large':print('subtotal without large:',accepted+rejected,'matched pairs,',accepted,'successes,',rejected,'expected errors,',get_count,'GETs per side')
        get_count+=g
        accepted+=ok
        rejected+=total-ok
        print(name,g,'GETs per side;',ok,'successes;',total-ok,'expected errors')
        if name=='large': print(trace.decode(),end='')
    print('including large:',accepted+rejected,'matched pairs,',accepted,'successes,',rejected,'expected errors,',get_count,'GETs per side')
if __name__=='__main__':
    materials(*sys.argv[1:])
