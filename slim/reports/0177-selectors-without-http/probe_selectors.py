from pathlib import Path
import os,sys,json,tempfile,hashlib,zipfile,subprocess as sp
from collections import Counter
W=Path(__file__).parent
sys.path.insert(0, str(Path.cwd() / 'tests'))
import wire
def load(installed, label):
    for p in ('mode', 'model'):
        path=installed/p
        with zipfile.ZipFile(W/(label+'-zip')/(p+'.zip')) as z:
            assert z.testzip() is None
            assert set(z.namelist()) and 'Cargo.toml' not in z.namelist()
            z.extractall(path)
            for info in z.infolist():
                (path/info.filename).chmod((info.external_attr >> 16) & 0o777)
        assert (path/'extension.json').read_bytes()==(Path('packages')/p/'extension.json').read_bytes()
        assert (path/'bin'/p).stat().st_mode&0o111
def digest(blob):
    return hashlib.sha256(blob).hexdigest()
def frame(v):
    return (json.dumps(v, ensure_ascii=False, separators=(',',':'))+'\n').encode()
def mode_probe(path):
    h=json.loads((path/'extension.json').read_text())
    def cfg(behavior='_default',mode='normal'):
        c=wire.state()['config']
        c['session_settings'][0]['control']['value']=behavior
        c['session_settings'][1]['control']['value']=mode
        return c
    script=[
        dict(type='hello',protocol=h['protocol'],features=h['required_features'],workspace='/workspace'),
        dict(type='session_snapshot',context='fixture',session_dir='/session',state=wire.state(),entries=[]),
        dict(type='render',context='fixture',session_dir='/session',view='badge',surface='badge'),
        dict(type='render',context='fixture',session_dir='/session',view='popup',surface='popup'),
        dict(type='action',view='popup',action='behavior_mode',value='review',sequence=1),
        dict(type='action',view='popup',action='mode',value='plan',sequence=2),
        dict(type='command_result',context='fixture',id='setting-1',session_dir='/session',config=cfg(behavior='review'),error=None),
        dict(type='command_result',context='fixture',id='setting-2',session_dir='/session',config=None,error='fixture rejection'),
        dict(type='action',view='popup',action='mode',value='plan',sequence=3),
        dict(type='command_result',context='fixture',id='setting-3',session_dir='/session',config=cfg('review','plan'),error=None),
        dict(type='action',view='popup',action='mode',value='not-in-values',sequence=4),
        dict(type='action',view='popup',action='mode',value='plan',sequence=5),
        dict(type='action',view='popup',action='mode',value='normal',sequence=6),
        dict(type='session_snapshot',context='fixture',session_dir='/other',state=wire.state(),entries=[]),
        dict(type='command_result',context='fixture',id='setting-4',session_dir='/session',config=cfg('review','plan'),error=None),
        dict(type='render',context='fixture',session_dir='/other',view='badge',surface='badge'),
        dict(type='render',context='fixture',session_dir='/other',view='popup',surface='popup'),
    ]
    result=sp.run(h['command'],cwd=path,input=b''.join(map(frame, script)),timeout=10,capture_output=True,check=True,env=os.environ|{'XDG_CONFIG_HOME':str(path.parent/'config')})
    assert not result.stderr, result.stderr
    v=[json.loads(x) for x in result.stdout.splitlines()]
    commands=[x for x in v if x['type']=='set_session']
    assert [(k['id'],k['setting']['id'],k['setting']['value']) for k in commands]==[('setting-1','behavior_mode','review'),('setting-2','mode','plan'),('setting-3','mode','plan'),('setting-4','mode','normal')],commands
    assert all(k['context']=='fixture' and k['session_dir']=='/session' and k['view']=='popup' for k in commands)
    badges=[(k['session_dir'], k['face']['text'],k['lines'][0].split()[-1]) for k in v if k['type']=='badge']
    assert badges[-1]==('/other','Из конфига','normal'),badges
    assert all(b[1:] == ('Из конфига','normal') for b in badges if b[0]=='/other'),badges
    expected=[('/session','Проверка',m) for m in ['plan','normal','plan']]
    for b in badges:
        if expected and b==expected[0]:expected.pop(0)
    assert not expected,badges
    return v
def compare(name,a,b):
    assert Counter(x['type'] for x in a)==Counter(x['type'] for x in b)
    # Different views use randomized HashMap iteration. Preserve order *within* each stream.
    def normalize(xs):
        out={}
        for x in xs:
            out.setdefault((x.get('view') or '',x['type']),[]).append(x)
        return b''.join(frame(row) for k in sorted(out) for row in out[k])
    assert normalize(a)==normalize(b),name
    print(name,len(a),dict(Counter(x['type'] for x in a)),'same-order',a==b,'normalized-sha',digest(normalize(a)))
labels=sys.argv[1:]
with tempfile.TemporaryDirectory(dir=W/'temp') as temp:
    sets=[]
    for label in labels:
        root=Path(temp)/label
        load(root,label)
        results=[]
        for kind in ('default','minimal+preview'):
            if kind=='minimal+preview':
                required={"widgets.badge_preview.v1"}
                for p in root.glob('*/extension.json'):required.update(json.loads(p.read_text())['required_features'])
                os.environ['PROTEUS_TEST_EXTENSION_HELLO']=json.dumps({'protocol':4,'features':sorted(required)})
            else:
                os.environ.pop('PROTEUS_TEST_EXTENSION_HELLO',None)
            wire.READS.clear();wire.WRITES.clear()
            v=wire.exercise(root)
            assert len(wire.READS)==len(wire.WRITES)==0,(wire.READS,wire.WRITES)
            assert sum(x['type']=='set_session' for x in v)==8
            results.append(v)
            print(label,kind,len(v),'set_session=8 HTTP=0')
        results.append(mode_probe(root/'mode'))
        sets.append(results)
        (W/(label+'-wire.json')).write_text(json.dumps(results,ensure_ascii=False))
    for i, label in enumerate(labels[1:],1):
        for k, a,b in zip(('default','minimal+preview','mode-acks'),sets[0],sets[i], strict=True):
            compare(f'{labels[0]}-vs-{label} {k}',a,b)
