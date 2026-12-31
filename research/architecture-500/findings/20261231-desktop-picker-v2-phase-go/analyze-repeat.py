"""Preregistered 8-repeat-control audit, combine all primary+repeat paired data."""
import csv,collections,statistics as st,math
primary=list(csv.DictReader(open('system.csv')))
repeat=list(csv.DictReader(open('repeat.csv')))
assert len(primary)==1296 and len(repeat)==288
parity={c:(int(n),int(b),d,o) for _,c,n,b,d,o in csv.reader(open('parity-system.log'))}
wanted={(s,c) for s in ('desktop','offer') for c in ('small4-absent','small4-full','1024-sparse','1024-near-cap-missing-one')}
def groups(rows,n,selected):
    g=collections.defaultdict(lambda:collections.defaultdict(list))
    for r in rows:
        k=(r['shape'],r['case'])
        if k not in wanted:
            assert selected is False
            continue
        count,package,d,o=parity[r['case']]
        assert int(r['models'])==count and int(r['package_bytes'])==package and r['hash']==(d if r['shape']=='desktop' else o)
        assert int(r['reps'])==(4096 if count==4 else 64)
        assert all(int(r[key])==0 for key in ('alloc_calls','alloc_bytes','free_bytes','live_start_bytes','live_end_bytes','peak_extra_requested_bytes'))
        g[k][int(r['pair'])].append(r)
    assert set(g)==wanted
    out={}
    for k,triples in g.items():
        assert set(triples)==set(range(n))
        values=[]
        for i,t in sorted(triples.items()):
            t=sorted(t,key=lambda r:int(r['order']));assert [int(r['order']) for r in t]==[0,1,2]
            assert [r['variant'] for r in t]==[['old','new','old'],['new','old','old'],['old','old','new']][i%3]
            a=[r for r in t if r['variant']=='old'];b=next(r for r in t if r['variant']=='new')
            rep=int(b['reps'])
            v=[]
            for m in ('wall_ns','cpu_ns'):
                x,y=(int(r[m])/rep/1000 for r in a);z=int(b[m])/rep/1000;u=math.sqrt(x*y)
                v.append((u,z,z/u,max(x,y)/min(x,y),z<u,z<min(x,y),z>max(x,y)))
            values.append(v)
        out[k]=values
    return out
a=groups(primary,9,False);b=groups(repeat,12,True)
out=[]
for k in sorted(wanted):
    for series,v in [('primary',a[k]),('repeat',b[k]),('combined',a[k]+b[k])]:
        row=dict(shape=k[0],case=k[1],series=series,pairs=len(v))
        for i,m in enumerate(('wall','cpu')):
            vals=[x[i] for x in v]
            for j,name in enumerate(('a_us','b_us','b_over_a','aa_spread')):
                row[m+'_'+name]=round(st.median(x[j] for x in vals),6)
            for j,name in enumerate(('wins','below_both','above_both'),start=4):
                row[m+'_'+name]=sum(x[j] for x in vals)
        out.append(row)
with open('repeat-summary.csv','x') as o:
    w=csv.DictWriter(o,fieldnames=list(out[0]));w.writeheader();w.writerows(out)
for r in out:
    print(f"{r['shape']} {r['case']} {r['series']} n{r['pairs']}: cpu {r['cpu_a_us']:.3f}->{r['cpu_b_us']:.3f}us B/A{r['cpu_b_over_a']:.3f} AA{r['cpu_aa_spread']:.3f} win/below/above {r['cpu_wins']}/{r['cpu_below_both']}/{r['cpu_above_both']}; wall {r['wall_a_us']:.3f}->{r['wall_b_us']:.3f}us B/A{r['wall_b_over_a']:.3f} AA{r['wall_aa_spread']:.3f} win/below/above {r['wall_wins']}/{r['wall_below_both']}/{r['wall_above_both']}")
print('PASS complete exact 8x12x3 repeat, parity and data/hash/order audit; combined 21 pairs each')
