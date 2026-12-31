import subprocess,statistics,sys, pathlib, csv
out=pathlib.Path(sys.argv[1]); exe=out/'bench'
cases=[(1000,1,'yes',4000),(4096,1,'yes',2000),(1000,20,'yes',4000),(4096,20,'yes',2000),(4096,0,'yes',2000),(10,1,'no',30000),(1000,20,'no',4000)]
def run(n,count,hint,loops,mode):
    s=subprocess.check_output(['taskset','-c','8',str(exe),str(n),str(count),mode,hint,str(loops)],text=True).strip().split()
    return int(s[-2]),int(s[-1])
csvfile=out/'pairs.csv'
with csvfile.open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['n','refs','hint','loops','pair','old_ns','new_ns','old2_ns','checksum'])
 for c in cases:
    old=[];new=[];old2=[]
    for i in range(7):
      a=run(*c,'old')
      b=run(*c,'new')
      a2=run(*c,'old')
      assert a[1]==a2[1]==b[1],(c,a,b,a2)
      w.writerow([*c,i,*[a[0],b[0],a2[0]],a[1]]);f.flush()
      old.append(a[0]/c[-1]);new.append(b[0]/c[-1]);old2.append(a2[0]/c[-1])
    print(c, 'old/new/old2 ns/op',*(round(statistics.median(x),2) for x in (old,new,old2)), 'wins',sum(b<a for a,b in zip(old,new)), 'aa range',min(round(b/a,3)for a,b in zip(old,old2)),max(round(b/a,3)for a,b in zip(old,old2)),flush=True)
