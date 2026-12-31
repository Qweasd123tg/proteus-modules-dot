import os, subprocess, time, re, statistics as st
exe='w-draft-source/harness/probe'
for name in ['a.png','c.png','random.webp','a.jpg']:
    for order in [('old','new','old'),('new','old','old'),('old','old','new'),('old','new','old'),('new','old','old')]:
        for mode in order:
            proc=subprocess.Popen(['taskset','-c','4',exe,'memory','w-draft-source/fixtures/'+name,mode],stdout=subprocess.PIPE,text=True)
            peaks=[];rss=[]
            while proc.poll() is None:
                try:
                    s=open(f'/proc/{proc.pid}/smaps_rollup').read()
                    a=re.search(r'^Pss_Anon:\s+(\d+)', s,re.M)
                    r=re.search(r'^Rss:\s+(\d+)', s,re.M)
                    if a: peaks.append(int(a[1]))
                    if r:rss.append(int(r[1]))
                except (FileNotFoundError,ProcessLookupError):pass
                time.sleep(0.0005)
            out=proc.communicate()[0].strip()
            print(out,f'peak_anon={max(peaks,default=-1)} maxrss={max(rss,default=-1)} samples={len(peaks)}',flush=True)
