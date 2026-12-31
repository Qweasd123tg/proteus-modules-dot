import gzip,json,sys
def enc(v): return json.dumps(v,ensure_ascii=False,separators=(',',':')).encode()
for path in sys.argv[1:]:
    original=gzip.open(path,'rb').read().splitlines()
    previous=None; baseline=0; candidate=0; fallback=0; unchanged=0
    for rev,raw in enumerate(original):
        root=json.loads(raw);assert enc(root)==raw
        baseline+=len(raw)
        keep=0
        if previous is not None:
            for a,b in zip(previous['children'],root['children']):
                if enc(a)!=enc(b):break
                keep+=1
        delta=enc(dict(base_revision=rev-1,revision=rev,keep_children=keep,children=root['children'][keep:]))
        # Only represent a nonempty proven retained prefix; root-level metadata unchanged.
        if previous is None or not keep or len(delta)>=len(raw):
            fallback+=1; candidate+=len(raw); reconstructed=root
        else:
            d=json.loads(delta)
            assert d['base_revision']==rev-1 and d['revision']==rev
            assert 0<=d['keep_children']<=len(previous['children'])
            reconstructed=dict(previous)
            reconstructed['children']=previous['children'][:d['keep_children']]+d['children']
            candidate+=len(delta)
            unchanged+=int(not d['children'] and keep==len(previous['children']))
        assert enc(reconstructed)==raw
        previous=reconstructed
    print(path,len(original),baseline,candidate,baseline-candidate,(baseline-candidate)/baseline*100,'fallbacks',fallback,'unchanged',unchanged)
