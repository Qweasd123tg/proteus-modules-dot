import collections, gzip, hashlib, itertools, json, subprocess, sys

manifest=json.load(open('packages/model/extension.json'))
binary=sys.argv[1]
output=gzip.GzipFile(filename="",mode="wb",fileobj=open(sys.argv[2],"wb"),mtime=0) if len(sys.argv)>2 else None
def hello(grouped,badge,steps,layout):
    features=manifest['required_features'][:]
    if grouped:features.append('widgets.picker.v4')
    if badge:features.append('widgets.badge_preview.v1')
    if steps:features.extend(['widgets.steps.state.v1','widgets.steps.empty_label.v1'])
    if layout:features.append('widgets.popup_layout.v1')
    return dict(type='hello',protocol=1,workspace='',server=dict(origin='',token=''),features=features)
def select(id,sel,choices):
    return dict(id=id,control=dict(type='select',value=sel,options=[dict(name=k,value=k) for k in choices]))
def snap(s='s',empty=False):
    cfg={} if empty else dict(model=dict(provider='own',name='old'),model_options=[dict(name='old',provider='own'),dict(name='new',provider='own')],session_settings=[select('model','old',['old','new']),select('reasoning_effort','effort:low',['effort:low','effort:high'])])
    return dict(type='session_snapshot',session_dir=s,context='w',state=dict(config=cfg),entries=[])
def render(v='p',surface='preview',s='s'):return dict(type='render',view=v,session_dir=s,context='w',surface=surface)
def action(n,name,val=None,v='p'):return dict(type='action',view=v,action=name,value=val,sequence=n)
def close(v='p'):return dict(type='close',view=v)
def run(events):
    b=b''.join((json.dumps(x,ensure_ascii=False,separators=(',',':'))+'\n').encode() for x in events)
    p=subprocess.run([binary],input=b,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,timeout=6)
    assert not p.stderr,p.stderr[:256]
    frames=[json.loads(x) for x in p.stdout.splitlines()]
    counts.update(x['type'] for x in frames);counts.update(cases=1,events=len(events),frames=len(frames),bytes=len(p.stdout))
    H.update(p.stdout)
    if output:output.write(p.stdout)
    return frames
counts=collections.Counter()
H=hashlib.sha256()
def summary(frame,label,step):
    assert frame['type']=='view'
    root=frame['root']
    if not root.get('transition'):root=root['children'][1]
    assert root['transition']=='summary',root
    assert root["children"][0]["children"][0]["label"]==label,root
    assert next(x for x in root["children"] if x["type"]=="steps")["selected"]==step,root
    counts.update(verified_summaries=1)

def test(features):
    greet=hello(*features)
    events=[greet,snap(),render(),render('q'),action(1,'models'),action(2,'model','Модель B'),action(3,'effort',1),action(4,'effort',99),action(5,'effort',None),action(6,'models'),render(surface='popup'),action(7,'models'),render(),render(surface='badge'),action(8,'model','oops'),render(surface='popup'),action(9,'model','new'),close(),close('q')]
    frames=run(events)
    assert [f['setting'] for f in frames if f['type']=='set_session']==[dict(id='model',value='new')]
    summary(frames[0],'Модель A',1)
    summary(frames[4],'Модель B',0)
    summary(frames[6],'Модель B',1)
    summary(frames[8],'Модель B',1)
    summary(frames[10],'Модель B',0)
    summary(frames[14],'old',0)
    summary(frames[17],'Модель A',1)
    for f in frames:
        if f.get('view')=='q':summary(f,'Модель A',1)
    for value in ['Модель B',dict(model='Модель C',provider='opencode'),dict(model='Модель D',provider='opencode'),{'model':None},1,None,True,{},'','🌐']:
        for page in ['popup','badge','close','switch']:
            events=[greet,snap(),render(),action(1,'models'),action(2,'model',value),action(3,'effort',0),action(4,'models'),action(5,'escape'),action(6,'models'),action(7,'back'),action(8,'models')]
            if page=='close':events.append(close())
            elif page=='switch':events.extend([snap('other'),render(s='other')])
            else: events.append(render(surface=page))
            events.extend([render(),close()])
            frames=run(events)
            assert all(f['type'] in ('view','badge') for f in frames)
            summary(frames[-1],'Модель A',1)
    events=[greet,snap(),render(surface='popup'),action(1,'models'),snap(empty=True),snap(),render(surface='popup'),close()]
    frames=run(events)
    summary(frames[-1],'old',0)
for features in itertools.product([False,True],repeat=4):test(features)
if output:output.close()
print(json.dumps(counts,sort_keys=True),H.hexdigest())
