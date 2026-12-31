import subprocess, statistics, re, os, tempfile, random
scenarios=[("focus",8192,64),("idle",8192,64),("focus",500,1000),("focus",20,5000),("clean",8192,64),("clean",20,5000),("changed",8192,24),("clear",8192,24),("changed",500,100),("clear",20,1000)]
def run(ver,s,out=None):
    env=os.environ.copy()
    if out:env["OUTPUT_JSON"]=out
    text=subprocess.check_output(["taskset","-c","3",f"/tmp/files-dirty-layout-{ver}",*map(str,s)], text=True,env=env)
    return int(re.search(r"ns_per=(\d+)",text)[1]),re.search(r"hash=([0-9a-f]+)",text)[1],text.splitlines()[0]
for s in scenarios:
    vals={"A":[],"X":[],"B":[]}; hs=set()
    with tempfile.TemporaryDirectory() as d:
        a,ha,info=run("before",s,d+"/a.json")
        b,hb,_=run("after",s,d+"/b.json")
        assert open(d+"/a.json","rb").read()==open(d+"/b.json","rb").read(),s
        print("CMP",s,info,flush=True)
    for i in range(9):
        order=[("before","A"),("before","X"),("after","B")]
        random.Random(i).shuffle(order)
        for ver,key in order:
            a,h,_=run(ver,s)
            vals[key].append(a);hs.add(h)
    assert len(hs)==1,hs
    for key in ("X","B"):
        a,x=vals["A"],vals[key]
        print(s,key,a,x,"median_us",statistics.median(a)/1e3,statistics.median(x)/1e3,"change",round((statistics.median(x)/statistics.median(a)-1)*100,2),"paired",round(statistics.median([(b/a-1)*100 for a,b in zip(a,x)]),2),"wins",sum(b<a for a,b in zip(a,x)),flush=True)
