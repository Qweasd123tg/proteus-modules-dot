import json,gzip,pathlib
enc=lambda v:json.dumps(v,ensure_ascii=False,separators=(',',':')).encode()
for rootpath in sorted(pathlib.Path(__file__).parent.glob('*.json.gz')):
    raw=gzip.open(rootpath,'rb').read(); root=json.loads(raw)
    svg=gzip.open(str(rootpath).replace('.json.gz','.svg.gz'),'rb').read().decode('utf8')
    assert enc(root)==raw and root['source']==svg
    descriptor=dict(root);descriptor['source']={'input_source':'current_exact_request'}
    wire=enc(descriptor); parsed=json.loads(wire); assert parsed['source']=={'input_source':'current_exact_request'}
    parsed['source']=svg
    assert enc(parsed)==raw
    print(rootpath.name,'source',len(svg.encode()),'actual',len(raw),'desc',len(wire),'reduction',round(100*(1-len(wire)/len(raw)),4),'byte exact')
