"""Reproduce synthetic, side-effect-free native loader A/B cases (Python 3.11)."""
from pathlib import Path
from copy import deepcopy
import collections, hashlib, json, os, tomllib, sys
root=Path('lab/inputs').resolve()
base=Path('base').resolve()
root.mkdir(parents=True,exist_ok=True)
rows=[]
def enc(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def toml(x):
    if isinstance(x,dict):return '{'+', '.join(enc(k)+' = '+toml(v) for k,v in x.items())+'}'
    if isinstance(x,list):return '['+', '.join(map(toml,x))+']'
    assert x is not None
    return enc(x)
def write(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.suffix=='.toml':
        text='# Preserve original editor inputs\n'+''.join(enc(k)+' = '+toml(v)+'\n' for k,v in obj.items())
        assert tomllib.loads(text)==obj
    else:text=json.dumps(obj,ensure_ascii=False,indent=1)+'\n'
    path.write_text(text)
    return path
def role(name,conf,**kw):return dict(name=name,description='demo '+name,config=conf,**kw)
def ref(name):return '/'+name.replace('~','~0').replace('/','~1')
def case(tag,path,suffix='',**kw):
    rows.append(dict(case=tag,path=str(path)+('#agent='+suffix if suffix else ''),**kw))
def preset(name):return {'provider':'fake','model':name}
profiles={'main':preset('large'),'cheap':preset('small'),'equal':preset('small'),'модель/~1':preset('штрих')}
modes={'light':{'title':'Лёгкий','tools':[]}}
declared={'model':'main','models':profiles,'modes':modes}
nested='deep/a~я'
roles=[
 role('inherit',{}),role('inline',{'model':'cheap'}),role('outer',{},model='equal'),
 role('legacy',{'active_provider':'cheap'}),role('external','other.profile.toml',model='main'),
 role('owned',{'model':'local','models':{'local':preset('only')}}),
 role('shadow',{'models':{'main':preset('overridden')}},model='main'),
 role('empty',{'models':{}}), role('old-empty',{'providers':{}}),
 role('old-owned',{'providers':{'local':preset('only')},'active_provider':'local'}),
 role('complex',{},model=preset('explicit')),role('workflow',{},execution='workflow'),
 role('workflow-fixed',{'model':'equal'},execution='workflow'),role('reader/~',{'agent_control':{'roles':[role(nested,{'model':'модель/~1'})]}}),
]
for ext in ('json','toml'):
    d=root/ext
    def put(name,obj):return write(d/(name+'.'+ext),obj)
    def add(tag,p,suffix='',**kw):case(ext+'/'+tag,p,suffix,**kw)
    both=dict(declared,agent_control={'roles':roles})
    main=put("profile#regular",both)
    add('root',main)
    for r in roles:
        name=r['name']
        for i,choice in enumerate(('main','модель/~1',None,'no-such-model')):
            add(f"role-edit/{name}/{i}",main,edit={'roles':{name:choice}})
        for i,choice in enumerate((None,'cheap','модель/~1')):
            add(f"child-edit/{name}/{i}",main,ref(name),edit={'selected':choice})
        add('child/'+name,main,ref(name))
    add("unknown-role",main,edit={'roles':{'missing':'main'}})
    for i,suffix in enumerate((ref('reader/~')+ref(nested),'/missing','/outer/missing','/external','/bad~g','//a','/')):
        add('selector/'+str(i),main,suffix)
    for i,choice in enumerate(('main','cheap','equal',None,'','missing','модель/~1')):
        add(f'root-edit/{i}',main,edit={'selected':choice})
    add('replace',main,edit={'presets':{**profiles,'new':preset('new')},'roles':{'inline':'new','outer':None}})
    add('replace-and-mode',main,edit={'presets':profiles,'roles':{'outer':'main'}},modes={'changed':{'title':'Updated'}})
    add('remove-in-use',main,edit={'presets':{'main':profiles['main']}})
    add('edit-inline-catalogue',main,ref('owned'),edit={'presets':profiles})
    add('edit-own-legacy',main,ref('old-owned'),edit={'presets':{**profiles,'local':preset('new')}})
    add('mode-only',main,modes={'other':{'title':'Другой','tools':['read_file']}})
    add('mode-invalid',main,modes={'_default':{}})
    for i,obj in enumerate(({}, {'include':[]}, {'include':[],**declared}, {'include':main.name}, {'include':[main.name],'model':'equal'}, {'include':[main.name],'agent_control':{'roles':[role('inline',{'model':'main'})]}}, {'include':main.name,'modes':{'extra':{}}})):
        src=put('wrapper'+str(i),obj)
        for label,op in [('read',{}),('select',{'edit':{'selected':'cheap'}}),('role',{'edit':{'roles':{'inline':'equal'}}}),('replace',{'edit':{'presets':profiles}}),('mode',{'modes':modes})]:
            add(f'include/{i}/{label}',src,**op)
        add(f'include-child/{i}',src,ref('inline'))
    for i,obj in enumerate(({'providers':profiles,'active_provider':'main'}, {'providers':{**profiles,'partial':{'provider':'fake'}}},{'providers':{'empty':{}}},{'models':{}},{'providers':{}}, {'providers':profiles,'model':'equal'}, {'models':profiles,'active_provider':'cheap'})):
        src=put('legacy'+str(i),obj)
        for label,op in [('read',{}),('select',{'edit':{'selected':'cheap'}}),('clear',{'edit':{'selected':None}}),('replace',{'edit':{'presets':profiles}})]:
            add(f'legacy/{i}/{label}',src,**op)
    invalid=[
        {'models':profiles,'providers':{}},{'models':[],'providers':{}},{'active_provider':'main',**declared},
        {'models':{'':preset('blank')}},{'models':{'bad':{'model':'missing'}}},{'models':{'bad':{'provider':'fake','model':' '}}},
        {'models':{'bad':'malformed'}},{'providers':[]},{'providers':{'bad':{'extra':1}}}, {'include':17},
        {'agent_control':{'roles':[]},'unknown':1}, {'model':'no-such','models':profiles},
        {'agent_control':{'roles':[role('dup',{}),role('dup',{})]}},
        {'agent_control':{'roles':[role('bad',{'model':'cheap'},model='equal')]},**declared},
        {'agent_control':{'roles':[role('bad',{'models':[],'providers':{}})]}},
        {'agent_control':{'roles':[role('bad',{},execution='workflow',model='cheap')]},**declared},
        {'agent_control':{'roles':[role('bad',{'include':'other.toml'})]}},
        {'agent_control':{'roles':[{'config':{},'description':'missing name'}]}},
        {'agent_control':{'roles':[role('bad','external.toml',model='missing')]}},
    ]
    for i,obj in enumerate(invalid):
        path=put('invalid'+str(i),obj)
        add('invalid/'+str(i),path)
        add('invalid-edited/'+str(i),path,edit={'selected':None})
    if ext=='json':
        for i,obj in enumerate(({'model':None},{'active_provider':None},{'model':None,'active_provider':'cheap'})):
            path=put('nullable'+str(i),dict(declared,agent_control={'roles':[role('outer',obj,model='cheap'),role('inner',obj)]}))
            add('null/'+str(i),path)
            add('null-child/'+str(i),path,ref('outer'),edit={'selected':'main'})
            add('null-clear/'+str(i),path,ref('outer'),edit={'selected':None})
            add('null-assign/'+str(i),path,edit={'roles':{'inner':'cheap'}})
    for i,(name,conf) in enumerate((('small',{}),('aliases',{'models':{f'alias{j}':preset('same') for j in range(128)}}))):
        path=put('large_'+name,dict(declared,agent_control={'roles':[role(f'layer{j}',conf) for j in range(24)]}))
        add('large/'+name,path)
    legacy_directory=d/'directory'
    write(legacy_directory/('a.'+ext),declared)
    add('directory',legacy_directory)
    add('directory-edit',legacy_directory,edit={'presets':profiles})
    add('directory-inline',legacy_directory,ref('inline'))
for path in sorted((base/'configs').glob('*.toml')):
    case('stock/'+path.name,path)
assert len(set(r['case'] for r in rows))==len(rows)
keyroot=Path.cwd().resolve().as_posix()
def digest(data):return hashlib.sha256(data).hexdigest()
Path('lab/cases.jsonl').write_text(''.join(enc(r)+'\n' for r in rows))
Path('lab/inputs.sha256').write_text(''.join(digest(p.read_bytes())+'  '+p.relative_to(Path.cwd()).as_posix()+'\n' for d in (root,base/'configs') for p in sorted(d.rglob('*')) if p.is_file()))
print('inputs',len(rows),'distinct names. JSON=',sum(r['case'].startswith('json/') for r in rows),'TOML=',sum(r['case'].startswith('toml/') for r in rows),'stock=',sum(r['case'].startswith('stock/') for r in rows))
