import subprocess, statistics, re, os, random, resource
scenarios=[("mixed",32,12,40,"fresh"),("rich",32,12,60,"fresh"),("math",2,4,1000,"fresh"),("plain",32,12,1000,"fresh"),("single",8,12,1000,"fresh"),("math",32,12,40,"fresh"),("sparse",32,12,40,"fresh")]
def cpu():
    r=resource.getrusage(resource.RUSAGE_CHILDREN);return r.ru_utime+r.ru_stime
def run(ver,s):
    t=cpu()
    out=subprocess.check_output(["taskset","-c","3",f"/tmp/math-blocks-{ver}",*map(str,s)],text=True)
    c=(cpu()-t)/s[3]
    return c*1e3,re.search(r"hash=([0-9a-f]+)",out)[1]
for s in scenarios:
    vals={"A":[],"X":[],"B":[]};hs=set()
    for i in range(9):
        order=[("before","A"),("before","X"),("v2","B")];random.Random(i).shuffle(order)
        for ver,key in order:
            a,h=run(ver,s);vals[key].append(a);hs.add(h)
    assert len(hs)==1,hs
    for key in ("X","B"):
        a,x=vals["A"],vals[key]
        print(s,key,"cpu_ms_per_render",a,x,"median",statistics.median(a),statistics.median(x),"change",round((statistics.median(x)/statistics.median(a)-1)*100,2),"paired",round(statistics.median([(b/a-1)*100 for a,b in zip(a,x)]),2),"wins",sum(b<a for a,b in zip(a,x)),flush=True)
