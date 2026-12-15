import collections,json,sys
from pathlib import PurePosixPath
def category(name):
    p=PurePosixPath(name.lower())
    lang=set('rs ts tsx js mjs cjs py sh c cpp h zig go css swift kt ps1 bash'.split())
    dirs=set(p.parts[:-1]); f=p.name
    if p.suffix[1:] not in lang:
        return 'non_code_paths'
    if dirs&{'vendor','third_party','node_modules','generated','dist'} or f.endswith(('.min.js','.bundle.js')):
        return 'vendor_or_generated_paths'
    if dirs&{'tests','test','fixtures','benches','examples','testdata'} or f in {'tests.rs','test.rs'} or f.startswith('test_') or f.endswith(('_test.rs','.test.ts','.test.js','.spec.ts')):
        return 'test_example_paths'
    if (dirs&{'scripts','.github','build','tools'} and 'src' not in dirs) or f=='build.rs':
        return 'tooling_paths'
    return 'remaining_source_paths'
data=[json.loads(line) for line in open(sys.argv[1],encoding='utf-8')]
count=int(sys.argv[2])
assert len(data)==4 and sum(len(d["proof"]) for d in data)==count
paths=[p["path"] for d in data for p in d["proof"]]
assert len(set(paths))==count
assert all(p["state"]=="applied" for d in data for p in d["proof"])
out={}
for d in data:
    g=collections.defaultdict(lambda: dict(added=0,removed=0,files=0,binary=0))
    for row in d["changes"]:
        for group in ('all_paths',category(row['path'])):
            n=g[group]; n['files']+=1
            if row['added'] is None:
                n['binary']+=1
            else:
                n['added']+=row['added']; n['removed']+=row['removed']
    for n in g.values():
        n['net']=n['added']-n['removed']
    out[d['repo']]=dict(checkpoint=d['checkpoint'],final=d['final'],count=len(d['proof']),alternate=sum(p['path']!=p['test'] for p in d['proof']),groups=g)
print(json.dumps(out,indent=2,sort_keys=True))
