"""Pure exact comparison of archived/new scope attribution; no real journals."""
from importlib.util import spec_from_file_location,module_from_spec
import itertools
import json
from pathlib import Path
import random
import statistics
import time
import tracemalloc

path=Path("examples/performance/history-scale/trace_scope.py")
def load(kind):
    spec=spec_from_file_location(str(kind),kind/path)
    m=module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

before,after=(load(k) for k in (Path("before"),Path("after")))
SCOPES=before.SCOPES
assert SCOPES==after.SCOPES

def marker(kind,phase,scope,t,jitter=0):
    return {"event":kind,"phase":phase,"scope_id":scope,"elapsed_us":t,"wall_time_ns":t*1000+jitter}

def sample(sequence,wall_us,width_us,pss,jitter=0):
    return dict(sequence=sequence,wall_ns=wall_us*1000+jitter,mono_ns=wall_us*1000,
                duration_ns=width_us*1000,pss_kib=pss,core_kib=pss//2,modules_kib=pss-pss//2)

def result(m,events,scans):
    try:
        r=m.spans(events,scans)
        return b"OK "+json.dumps(r,separators=(",",":"),ensure_ascii=False).encode()
    except (ValueError,TypeError,KeyError) as e:
        return f"ERR {type(e).__name__}: {e}".encode()

def scenario(n,notes,columns,noise,*,jitter=0,reused=False):
    events=[]
    for j in range(n):
        off=100+j*1000
        scope=(j%3 if reused else j+1)
        phase=SCOPES[j%len(SCOPES)]
        events.append(marker("begin",phase,scope,off,jitter))
        for i in range(1,notes+1):
            events.append(marker("sample",f"step{i}",scope,off+i*20,jitter))
        events.append(marker("end",phase,scope,off+900,jitter))
    for j in range(noise):
        scope=n+50+j//4 if j%2 else None
        events.append(marker("point" if scope is None else "sample","unrelated",scope,j*71,jitter))
    scans=[]
    for j in range(columns):
        t=90+(j*47)%(max(n,1)*1000)
        scans.append(sample(j,t,(j%5)*11,10+j%8,jitter))
    return events,scans

def corpus():
    r=random.Random(33152)
    yield [], []
    yield [], [sample(1,3,1,80)]
    yield [marker("point","unknown",None,12)], []
    for n,note,columns,noise in itertools.product((0,1,2,4,20),(0,1,4),(1,16,60),(0,16,40)):
        events,scans=scenario(n,note,columns,noise)
        yield events,scans
        yield list(reversed(events)),list(reversed(scans))
    for i in range(3000):
        n=r.randrange(1,12)
        events,scans=scenario(n,r.randrange(0,6),r.randrange(2,80),r.randrange(0,80),
                              jitter=r.randrange(-3000,3001),reused=i%9==0)
        mut=r.randrange(13)
        at=r.randrange(len(events))
        old=events[at]
        if mut==0:events.pop(at)
        elif mut==1:events.append(dict(old))
        elif mut==2:events[at]=dict(old,scope_id=None)
        elif mut==3:events[at]=dict(old,elapsed_us=old["elapsed_us"]+1000)
        elif mut==4:events[at]=dict(old,wall_time_ns=old["wall_time_ns"]-1000)
        elif mut==5:events[at]=dict(old,phase="other")
        elif mut==6:events[at]=dict(old,event="point")
        elif mut==7:r.shuffle(events)
        elif mut==8:r.shuffle(scans)
        elif mut==9:events[at]=dict(old,scope_id=8000+i)
        elif mut==10:scans.insert(r.randrange(len(scans)),sample(1111,150,0,999))
        elif mut==11:events.append(marker("sample","arbitrary",r.randrange(0,n),r.randrange(n*1000)))
        yield events,scans

class Counted(list):
    def __init__(self,rows):
        super().__init__(rows)
        self.calls=0
        self.visits=0
    def __iter__(self):
        self.calls+=1
        for row in super().__iter__():
            self.visits+=1
            yield row

def timed(m,events,scans,reps):
    start=time.perf_counter_ns()
    for _ in range(reps):
        m.spans(events,scans)
    return (time.perf_counter_ns()-start)/reps

def peak(m,events,scans):
    tracemalloc.start()
    m.spans(events,scans)
    _,maximum=tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return maximum

def main():
    total=success=length=0
    for events,scans in corpus():
        a=result(before,events,scans)
        b=result(after,events,scans)
        assert a==b,(events,scans,a,b)
        total+=1
        length+=len(a)
        success+=a.startswith(b"OK")
    print(total,"exact outputs",success,"accepted",total-success,"same errors",length,"compared bytes")
    for label,args,reps in [("narrow",(1,2,10,12),1500),("regular",(4,5,32,24),600),
                            ("wide_scope",(4,10,160,60),180),("many_unrelated",(4,5,120,4000),35),
                            ("all_diagnostic",(40,35,100,750),40),("no_scope",(0,0,5,2400),45)]:
        events,scans=scenario(*args)
        bv,nv=Counted(events),Counted(events)
        assert before.spans(bv,scans)==after.spans(nv,scans)
        times=[[],[]]
        for repetition in range(6):
            order=[0,1] if repetition%2==0 else [1,0]
            for i in order:
                times[i].append(timed((before,after)[i],events,scans,reps))
        print(label,len(events),len(scans),
              f"events visits {bv.calls}/{bv.visits} -> {nv.calls}/{nv.visits}",
              "median_us / peak_B old,new",
              *(round(statistics.median(times[i])/1000,2) for i in (0,1)),
              peak(before,events,scans),peak(after,events,scans))

main()
