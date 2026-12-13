"""Same requests, layouts and ownership expectations as ARCH34. No I/O."""
from copy import deepcopy as cp
import json, os, tomllib
from write_cases import role, configure, encode, toml
def item(doc,selector):
    for name in selector:
        doc=next(v["config"] for v in doc["agent_control"]["roles"] if v["name"]==name)
    return doc
def config(tag):
    return {"marker":tag,"nested":{"batch":[3,1,4]}}
P={k:config("p-"+k) for k in ('left','right','pinned')}
Q={k:config("new-"+k) for k in P}
local={"spare":config("d"),"pinned":P["pinned"],"child":config("c")}
def descriptor(command,ids):
    return {"command":command,"exports":{"model":{k:{} for k in ids}}}
def seed(id="new.id/я", settings=True):
    pkg={"id":"model-"+id,"command":["/fixture/new/true"],"exports":{"model":[id]},"replace":[],"env_allowlist":[]}
    if settings:pkg["initial_config"]={"model":{id:config("seed "+id)}}
    return pkg
def replace():
    pkg={"id":"installed-package","command":["/fixture/new/true"],"exports":{"model":["spare"],"tool":["read_file"]},"replace":[{"id":"pkg_alias","command":"/usr/bin/true","expected_executable":"/usr/bin/true"}],"initial_config":{}}
    return pkg
def compose(style,depth):
    own=cp(local)
    if style=='absent':own=None
    if style=='empty':own={}
    if style=='sole':own={'spare':config("last")}
    child={"components":{"pkg_alias":descriptor('/usr/bin/true',['spare'])},"module_config":{"tool":{"probe":{"enabled":False}}}}
    if style!='sole': child['components']['pkg_alias']['exports']['tool']={'read_file':{}}
    if own is not None: child['module_config']['model']=own
    if style in ('reset','switch'):
        child['providers']={'mine':dict(provider='child',model='smaller')}
    choice={'model':'mine'} if style=='reset' else {}
    doc,sel=cp(configure(role(child,**choice),depth))
    doc['models']={k:dict(provider=k,model=k+'-model') for k in P}
    doc['models']['main']=cp(doc['models']['left'])
    doc['model']='main'
    doc['components']={'root_source':descriptor('/fixture/parent/true',P)}
    doc['module_config']={'model':cp(P)}
    return doc,sel,own
def expanded(doc):
    lines=[]
    def table(cfg,head):
        for key,value in cfg.items():
            if isinstance(value,dict) or key=='roles':continue
            if key=='marker' and value=='p-pinned':lines.append('# retained pin')
            lines.append(json.dumps(key)+' = '+toml(value))
        for key,value in cfg.items():
            child=(head+'.' if head else '')+json.dumps(key)
            if key=='roles':
                for role in value:
                    lines.append('[['+child+']]')
                    table(role,child)
            elif isinstance(value,dict):
                lines.append('['+child+']')
                table(value,child)
    table(doc,'')
    text='\n'.join(lines)+'\n'
    assert tomllib.loads(text)==doc
    return text
def form(doc,ext):
    if ext=='toml' and os.environ.get('WIDE')=='1':
        return expanded(doc)
    return encode(doc,ext)
def cases():
    for ext in (('toml',) if os.environ.get('WIDE')=='0' else ('json','toml')):
        for depth in (0,1):
            for style in ('partial','absent','empty','sole','reset','switch'):
                doc,sel,old=compose(style,depth)
                post={'model':None} if style=='reset' else ({'model':'mine'} if style=='switch' else {})
                after={k:v for k,v in P.items() if k not in (old or {})}
                full={**P,**(old or {})}
                calls={
                    'alias-or-noop':{},
                    'tools-only':dict(tools_enabled=[]),
                    'seed':dict(component_packages=[seed()]),
                    'no-seed':dict(component_packages=[seed(settings=False)]),
                    'remove':dict(remove_model_connections=['spare']),
                    'both':dict(component_packages=[seed('brand'),seed('another')],remove_model_connections=['spare']),
                    'slot-empty':dict(module_config={'model':{}}),
                    'slot-other':dict(module_config={'tool':{'probe':{'enabled':True}}}),
                    'slot-full':dict(module_config={'model':{**full,'right':config('edit-right')}}),
                    'slot-equal':dict(module_config={'model':full}),
                    'slot-partial':dict(module_config={'model':{'right':config('edit-right')}}),
                    'priority':dict(component_packages=[seed('brand')],module_config={'model':{'brand':config('instead'),'spare':config('late-remove')}},remove_model_connections=['spare']),
                    'seed-then-empty':dict(component_packages=[seed('brand')],module_config={'model':{}}),
                    'bad-existing':dict(component_packages=[seed('left')]),
                    'bad-remove':dict(remove_model_connections=['left']),
                    'bad-repeat':dict(remove_model_connections=['spare','spare']),
                    'bad-unknown':dict(remove_model_connections=['missing']),
                    'bad-seed':dict(component_packages=[dict(seed('brand'),initial_config={'model':{'other':{}}})]),
                }
                if style!='sole':
                    calls['replace']=dict(component_packages=[replace()])
                    calls['bad-replace-seed']=dict(component_packages=[dict(replace(),initial_config={'model':{'spare':{'invalid':True}}})])
                if style=='switch':calls.pop('bad-existing')
                for name,args in calls.items():
                    tag=f'{ext}/{depth}/{style}/{name}'
                    data=cp(old)
                    for pkg in args.get('component_packages',[]):
                        conf=pkg.get('initial_config',{}).get('model',{})
                        if conf:data={**(data or {}),**conf}
                    if 'model' in args.get('module_config',{}):data=cp(args['module_config']['model'])
                    for x in args.get('remove_model_connections',[]):
                        if data is not None:data.pop(x,None)
                    yield tag,cp(doc),sel,{**post,**args},data
