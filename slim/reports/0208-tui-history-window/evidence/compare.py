"""Compare paired --nocapture logs from the same fixtures and count stock tests."""
from pathlib import Path
import hashlib,re,sys
def result(side,name,n):
    content=Path(f'{side}.{name}.log').read_text()
    assert f'test result: ok. {n} passed; 0 failed;' in content, (side,name,'not successful')
    return content
def sample(side,name,prefix,expected):
    lines=result(side,name,1).splitlines()
    trace=[]
    for line in lines:
        if line.startswith(prefix):trace.append(line)
        elif ' ... '+prefix in line:trace.append(line.split(' ... ',1)[1])
    assert len(trace)==expected,(side,name,len(trace))
    return ('\n'.join(trace)+'\n').encode()
def suite(side):
    stock=result(side,'stock',30)
    tests=sorted(re.findall(r'^test (\S+) \.\.\. ok$',stock,re.M))
    assert len(tests)==30
    return [('\n'.join(tests)+'\n').encode(),sample(side,'diff','AB ',330),
            sample(side,'resident_tail','AB ',12),sample(side,'children','CHILD ',231)]
def compare(before,after):
    left,right=suite(before),suite(after)
    assert left==right
    for name,trace in zip(('stock','diff','resident_tail','children'),left):
        digest=hashlib.sha256(trace).hexdigest()
        if name=='diff':assert digest=='33d85ad058fdd79a08e461c310985a115f1fed17ebd81b6b9bf47e2722351387'
        print(name,len(trace.splitlines()),len(trace),digest)
    ch=left[-1].decode().splitlines()
    print('child GETs:',sum(int(line.split(' ')[5]) for line in ch))
    print('matched rows, errors and ordered request checks: test assertions; JSON compared by digest')
def counts(before,after):
    def read(side):
        pairs=[]
        for line in result(side,'resident_tail',1).splitlines():
            if 'COPIED ' in line:
                pairs.append(tuple(map(int,line.split('COPIED ')[1].split())))
        assert len(pairs)==12
        return pairs
    print('total base start end previous_slice_len candidate_slice_len')
    for left,right in zip(read(before),read(after)):
        n,b,s,e,x=left
        assert right[:4]==left[:4] and x==max(0,e-b)
        assert right[-1]==x-max(0,s-b)
        print(*left,right[-1])
if __name__=='__main__':
    if len(sys.argv)==4 and sys.argv[-1]=='--count':counts(*sys.argv[1:3])
    else:compare(*sys.argv[1:3])
