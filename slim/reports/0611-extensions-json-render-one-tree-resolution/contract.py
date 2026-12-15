"""Paired local stdio check; pass one or more built json-render executables."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import os


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':'))


def branches(kind, n):
    ids = [f'у{i}' for i in range(n)]
    root = {'type':kind, 'children':ids[::-1]}
    if kind.lower() == 'tabs':
        root['props'] = {'labels':[f'🧭{i}' for i in range(n)]}
    elements = {'r':root}
    for i, key in enumerate(ids):
        if i % 4 == 0:
            value = {'type':'Text','props':{'text':key}}
        elif i % 4 == 1:
            value = {'type':'Metric','props':{'label':key, 'value':i}}
        elif i % 4 == 2:
            value = {'type':'Table','props':{'columns':[key], 'rows':[[False]],'filterable':True}}
        else:
            value = {'type':'Stack'}
        elements[key] = value
    return {'root':'r', 'elements':elements}


def chain(n):
    elements = {str(n): {'type':'Text', 'props':{'text':'ok'}}}
    for i in range(n):
        item = {'type':['Stack','Card','Tabs'][i%3], 'children':[str(i+1)]}
        if i % 3 == 2:
            item['props'] = {'labels':[str(i)]}
        elements[str(i)] = item
    return {'root':'0','elements':elements}


def cases():
    # Check aliases, order, first/last failure and omission vs explicit [].
    for kind in ('Stack','Card','Tabs','stack','card','tabs'):
        tabs = kind.lower() == 'tabs'
        empty = branches(kind, 0)
        del empty['elements']['r']['children']
        yield empty, True
        for n in (0,1,2,3,4,7,8,9,19,31,32,33):
            yield branches(kind,n), True
        for n in (1,2,5,10):
            for pos in range(n):
                for invalid in (None,{},[],False,31,'missing','r','у0' if pos<n-1 else 'missing2'):
                    case = branches(kind,n)
                    case['elements']['r']['children'][pos] = invalid
                    yield case, False
                if tabs:
                    for label in (None,[],23,{},False):
                        case = branches(kind,n)
                        case['elements']['r']['props']['labels'][pos] = label
                        yield case, False
            if tabs:
                for p in (None,{},'x',{'labels':['x']*(n-1)}, {'labels':['x']*n,'other':True}):
                    case = branches(kind,n)
                    case['elements']['r']['props'] = p
                    yield case, False
            case = branches(kind,n)
            case['elements']['r']['children'] = None
            yield case, False
            case = branches(kind,n)
            case['elements']['orphan'] = {'type':'Text','props':{'text':'orphan'}}
            yield case, False
        case = branches(kind,4)
        case['elements']['у0'] = {'type':'Card','children':['у1']}
        yield case, False
    for n in (1,2,4,11,23,24,25,26):
        yield chain(n), n <= 24
    for kind in ('Stack','Card','Tabs'):
        for n in (1998,1999,2000):
            case = branches(kind,n)
            assert len(encode(case).encode()) < 256*1024
            yield case, n < 2000
    for n in (256*1024-1,256*1024,256*1024+1):
        payload = encode(branches('Stack',1))
        yield payload + ' '*(n-len(payload.encode())), n<=256*1024
    # Named-vs-inline shape decides which scalar cells may be displayed.
    for value in (True,False,None,0,1,-3,2.5,'',{},[]):
        for kind,props in (
            ('metric',{'label':'m','value':value}),
            ('table',{'columns':['n'],'rows':[[value]],'filterable':True}),
            ('text',{'text':value})):
            direct = {'type':kind,**props}
            named = {'root':'r','elements':{'r':{'type':kind,'props':props}}}
            yield direct, isinstance(value,str)
            yield named, isinstance(value,str) or (kind!='text' and isinstance(value,(int,float)))
            yield {**direct, 'elements':value},False
        yield {'root':'r','elements':value}, False
    for k in ('Stack','Card','Tabs'):
        for malformed in (None,20,True,'x',[],{}):
            case = branches(k,3)
            case['elements']['r']['children'][1] = 'missing'
            case['elements']['r']['children'][2] = malformed
            yield case, False
    yield {'type':'stack'}, True
    yield {'type':'card','children':[]},True
    yield {'type':'tabs','tabs':[{'label':'ok','children':[]}]},True
    yield {'type':'text','text':'elements'},True
    yield {'type':'text','text':'direct','root':'bad'},False
    yield {'type':'text','text':'direct','elements':None},False
    yield {'type':'button','label':'Not a display widget'},False
    for data in ('[]','{','null','true','{"type":"not-a-widget"}'):
        yield data, False


def run(binary, features):
    req = [{'type':'hello','protocol':1,'workspace':'/fixture','features':features}]
    expected = []
    for idx,(case,ok) in enumerate(cases(),1):
        # Individually released views; same IDs reused by alternating contexts.
        a = idx%2
        view = f'pane{idx%7}'
        ctx = {'context':f'ctx{a}', 'session_dir':f'/s{a}'}
        if idx<=2:
            req.append({'type':'context', 'workspace':'/fixture', **ctx})
        data = case if isinstance(case,str) else encode(case)
        req.append({'type':'render',**ctx,'surface':'content','view':view,
                    'content':{'language':'json-render','source':data,
                               'source_revision':idx,'context':{}}})
        expected.append((ok,view,idx,ctx['session_dir']))
        req.append({'type':'close',**ctx,'view':view})
    payload = ''.join(encode(r)+'\n' for r in req).encode()
    with TemporaryDirectory() as tmp:
        proc = subprocess.run([str(binary.resolve())],input=payload, capture_output=True,
                              cwd=tmp, timeout=90,check=True,
                              env={**os.environ,'XDG_CONFIG_HOME':tmp})
    assert not proc.stderr, proc.stderr[:512]
    rows = [json.loads(line) for line in proc.stdout.split(b'\n') if line]
    assert len(rows)==len(expected), (len(rows),len(expected))
    for msg,(ok,view,i,session) in zip(rows, expected, strict=True):
        assert msg['type']==('view' if ok else 'content_error'), (i,str(msg)[:280])
        assert (msg['view'],msg['source_revision'],msg['session_dir'])==(view,i,session)
    return proc.stdout, (len(req),Counter(r['type'] for r in rows))


def main():
    assert len(sys.argv)>1
    expected = None
    for filename in sys.argv[1:]:
        output = b''
        for opt in ([],['widgets.table.filterable.v1']):
            data,counts=run(Path(filename),['surfaces.content.v1','widgets.svg.v1',
                    'surfaces.preview.v1','manifest.agent_instructions.v1',*opt])
            output+=data
            print(Path(filename).name, opt, counts)
        if expected is not None:
            assert output==expected
        expected = output
        print(len(output),sha256(output).hexdigest())


if __name__=='__main__':
    main()
