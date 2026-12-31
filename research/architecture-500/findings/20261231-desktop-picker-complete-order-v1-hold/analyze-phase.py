"""Validate exact raw picker data and compute balanced paired medians, no fixture execution."""
import csv,collections,statistics as st,math,pathlib as P
with open('parity-system.log') as f:
    parity={c:(int(n),int(b),d,o) for _,c,n,b,d,o in csv.reader(f)}
assert P.Path('parity-system.log').read_bytes()==P.Path('parity-counting.log').read_bytes()
C=list(csv.DictReader(open('counting.csv')))
S=list(csv.DictReader(open('system.csv')))
assert len(C)==88 and len(S)==1188 and len(parity)==22
for r in C+S:
    n,b,d,o=parity[r['case']]
    assert int(r['models'])==n and int(r['package_bytes'])==b and r['hash']==(d if r['shape']=='desktop' else o)
keys=collections.defaultdict(dict)
for r in C:
    key=(r['shape'],r['case']);assert r['variant'] not in keys[key];keys[key][r['variant']]=r
    assert int(r['live_end_bytes'])-int(r['live_start_bytes'])==int(r['alloc_bytes'])-int(r['free_bytes'])
    assert int(r['peak_extra_requested_bytes'])>=max(0,int(r['live_end_bytes'])-int(r['live_start_bytes']))
    assert int(r['peak_extra_requested_bytes'])<=int(r['alloc_bytes'])
    assert int(r['live_end_bytes'])==int(r['live_start_bytes'])
for r in S:assert all(int(r[k])==0 for k in ('alloc_calls','alloc_bytes','free_bytes','live_start_bytes','live_end_bytes','peak_extra_requested_bytes'))
groups=collections.defaultdict(lambda:collections.defaultdict(list))
for r in S:groups[(r['shape'],r['case'])][int(r['pair'])].append(r)
assert len(groups)==44 and set(groups)==set(keys)
result=[]
for (shape,case),g in groups.items():
    assert set(g)==set(range(9));a0=keys[(shape,case)]['old'];b0=keys[(shape,case)]['new'];reps=int(a0['reps']);assert int(b0['reps'])==reps
    row={'shape':shape,'case':case,'models':int(a0['models']),'package_bytes':int(a0['package_bytes']),'reps':reps,'hash':a0['hash']}
    vals=[]
    for i,t in sorted(g.items()):
        t=sorted(t,key=lambda r:int(r['order']));assert [int(r['order']) for r in t]==[0,1,2]
        assert [r['variant'] for r in t]==[['old','new','old'],['new','old','old'],['old','old','new']][i%3]
        assert all(int(r['reps'])==reps for r in t)
        a=[r for r in t if r['variant']=='old'];b=next(r for r in t if r['variant']=='new')
        v=[]
        for m in ('wall_ns','cpu_ns'):
            x,y=(int(r[m])/reps/1000 for r in a);z=int(b[m])/reps/1000;u=math.sqrt(x*y)
            v.append((u,z,z/u,max(x,y)/min(x,y),z<u,z<min(x,y),z>max(x,y)))
        vals.append(v)
    for j,m in enumerate(('wall','cpu')):
        v=[x[j] for x in vals]
        for i,name in enumerate(('a_us','b_us','b_over_a','aa_spread')):
            row[m+'_'+name]=round(st.median(x[i] for x in v),6)
        for i,name in enumerate(('wins','below_both','above_both'),start=4):
            row[m+'_'+name]=sum(x[i] for x in v)
    for tag,r in [('old',a0),('new',b0)]:
        row[tag+'_alloc_calls_per_sort']=int(r['alloc_calls'])/reps
        row[tag+'_alloc_bytes_per_sort']=int(r['alloc_bytes'])/reps
        row[tag+'_freed_bytes_per_sort']=int(r['free_bytes'])/reps
        row[tag+'_live_start_bytes']=int(r['live_start_bytes'])
        row[tag+'_live_end_bytes']=int(r['live_end_bytes'])
        row[tag+'_peak_extra_requested_bytes']=int(r['peak_extra_requested_bytes'])
    result.append(row)
with open('phase-summary.csv','x') as o:
    w=csv.DictWriter(o,fieldnames=list(result[0]));w.writeheader();w.writerows(result)
print('PASS: 22 parity rows in both modes, 44x9x3 fresh System rows, 88 Counting rows, exact per-group hashes/all cardinality/order/reps, all allocation balance and peak bounds; live_end==live_start in all 88 Counting rows')
def text(r):
    return f"| {r['shape']} | {r['case']} | {r['cpu_a_us']:.2f}→{r['cpu_b_us']:.2f} | {r['cpu_b_over_a']:.3f}/{r['cpu_aa_spread']:.3f} | {r['cpu_wins']}/{r['cpu_below_both']}/{r['cpu_above_both']} | {r['wall_a_us']:.2f}→{r['wall_b_us']:.2f} | {r['wall_b_over_a']:.3f}/{r['wall_aa_spread']:.3f} | {r['wall_wins']}/{r['wall_below_both']}/{r['wall_above_both']} | {r['old_alloc_calls_per_sort']:g}→{r['new_alloc_calls_per_sort']:g} | {r['old_alloc_bytes_per_sort']:g}→{r['new_alloc_bytes_per_sort']:g} | {r['old_peak_extra_requested_bytes']}→{r['new_peak_extra_requested_bytes']} |"
with open('phase-table.md','x') as o:
    o.write('| Shape | Case | CPU A→B µs | B/A · A/A | Win/below/above | Wall A→B µs | B/A · A/A | Win/below/above | Allocs/sort | Requested B/sort | Requested extra peak B |\n')
    o.write('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n')
    for r in result:o.write(text(r)+'\n')
