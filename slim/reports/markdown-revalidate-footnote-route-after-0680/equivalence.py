"""Use the original ARCH148 fixture as an independent baseline; require a surgical diff."""
import hashlib
import itertools
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

assert len(sys.argv)==7, "ARCH148_report stock minimal stack corrected_minimal corrected_stack"
sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from wire_probe import case,sequences

def compare(group, seqs, expected, check_hash=False):
    before,after,cold=[hashlib.sha256() for _ in range(3)]
    pairs=kept=updated=old_bytes=new_bytes=0
    with ThreadPoolExecutor(max_workers=2) as workers:
        for i,seq in enumerate(seqs,1):
            results=list(workers.map(case,sys.argv[2:],itertools.repeat(seq)))
            assert results[0]==results[1]==results[2], ("baseline drift",group,i)
            assert results[3]==results[4], ("fixed pair drift",group,i)
            (old,stale),(new,remaining)=results[0],results[3]
            assert not remaining,(group,i,remaining)
            assert stale==expected(i),(group,i,stale,expected(i))
            before.update(old)
            after.update(new)
            old_bytes+=len(old)
            new_bytes+=len(new)
            oldrows,newrows=old.splitlines(keepends=True),new.splitlines(keepends=True)
            assert len(oldrows)==len(newrows)==2*len(seq)
            for j in range(0,len(oldrows),2):
                pairs+=1
                rev=j//2+1
                assert oldrows[j+1]==newrows[j+1],("changed fresh",group,i,rev)
                cold.update(newrows[j+1])
                if rev not in stale:
                    assert oldrows[j]==newrows[j],("changed unrelated",group,i,rev)
                    kept+=1
                    continue
                old_warm,new_warm=json.loads(oldrows[j]),json.loads(newrows[j])
                assert old_warm.pop("root")!=new_warm.pop("root")
                assert old_warm==new_warm,("metadata",group,i,rev)
                updated+=1
            if i%10==0: print(group,i,"sequences done",flush=True)
    print(group,"sequences",i,"updates",pairs,"unchanged",kept,"fixed",updated,flush=True)
    print(group,"before",old_bytes,before.hexdigest(),flush=True)
    print(group,"after",new_bytes,after.hexdigest(),flush=True)
    print(group,"all fresh",cold.hexdigest(),flush=True)
    if check_hash:
        assert before.hexdigest()=="cd6eb2aab96532e554f991d047855be36e53c6dfa8552574ad07b4e1ad5480e9"
        assert (pairs,kept,updated)==(683,671,12)

if __name__=="__main__":
    stale={7,8,13,14,25,26,31,32,43,44,49,50}
    compare("arch148", sequences(),lambda i:[10] if i in stale else [],True)
