"""54 ARCH34 requests. Generator only; the A/B oracle is now descriptor-aware."""
from bindings import role,config,descriptor,seed,encode

def cases():
    for ext in ['json','toml']:
        for mode in ['root','include','external-file']:
            for name,post in [
                ('noop',{}),('tools',{'tools_enabled':[]}),('select',{'model':'left'}),
                ('slot-empty',{'module_config':{'model':{}}}),('slot-fresh',{'module_config':{'model':{'left':config('fresh')}}}),
                ('other-slot',{'module_config':{'tool':{'probe':{}}}}),('seed',{'component_packages':[seed('xyz')]}),
                ('delete',{'remove_model_connections':['spare']}),('invalid',{'remove_model_connections':['bad']}),
            ]:
                case=f'{ext}/{mode}/{name}'
                source={'model':'main','models':{'main':{'provider':'left','model':'a'},'left':{'provider':'left','model':'b'}},
                        'module_config':{'model':{'left':config('left'),'spare':config('unused')}},
                        'components':{'model-left':descriptor('/usr/bin/true',['left']), 'model-unused':descriptor('/usr/bin/true',['spare'])}}
                extra = {}
                if mode == 'include':
                    base = 'base.' + ext
                    extra[base] = encode(source,ext)
                    source = {'include':base}
                elif mode == 'external-file':
                    extra['outer.'+ext] = encode({'agent_control':{'roles':[role('input.'+ext)]}},ext)
                yield case,source,post,extra
