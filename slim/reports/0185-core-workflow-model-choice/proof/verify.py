"""Run the optional roundtrip.rs probe in two native Rust test binaries.
No network or user profiles. Requires Python 3.11 and two test executables."""
from pathlib import Path
from collections import Counter
import copy, hashlib, json, os, subprocess as sp, sys, tempfile, tomllib
BINS=list(map(lambda p: Path(p).resolve(),sys.argv[1:]))
assert len(BINS)==2
GUARD='detached workflow role must select its model in the child config'
def j(x):
    return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def toml(x):
    if isinstance(x,dict):return '{'+', '.join(j(k)+' = '+toml(v) for k,v in x.items())+'}'
    if isinstance(x,list):return '['+', '.join(map(toml,x))+']'
    assert x is not None
    return j(x)
def decode(txt,ext):
    return json.loads(txt) if ext=='json' else tomllib.loads(txt)
def encode(x,ext):
    text=json.dumps(x,ensure_ascii=False,indent=2)+'\n' if ext=='json' else '# workflow test\n'+''.join(j(k)+' = '+toml(v)+'\n' for k,v in x.items())
    assert decode(text,ext)==x
    return text
def preset(model):return {'provider':'fake','model':model}
catalogue={'main':preset('large'),'cheap':preset('small'),'equal':preset('small'),'э/~':preset('variant')}
def fixture(execution,legacy,style):
    child={'modules':{'workflow':'coding.single_loop'},'permissions':{'mode':'plan'},'tools':{'enabled':['read_file']},'runtime':{'model_timeout_ms':44444}}
    role={'name':'fixed','description':'test','config':child}
    if execution!='default':role['execution']=execution
    if style=='chosen':child['model']='cheap'
    if style=='old':child['active_provider']='cheap'
    if style=='invalid':role['model']='cheap'
    if style=='own':child['models']={'private':preset('independent')}
    if style=='empty':child.clear()
    if style=='null':child['model']=None
    if style=='external':role['config']='external.toml'
    sibling={'name':'sibling','description':'unchanged','model':'main','config':{}}
    return {('active_provider' if legacy else 'model'):'main',('providers' if legacy else 'models'):catalogue,
        'module_config':{'model':{'fake':{'implementation':'fake'}}},'permissions':{'mode':'normal'},
        'agent_control':{'surface':'task','roles':[sibling,role]}}
def prepare(directory):
    rows=[]
    for ext in ['json','toml']:
      for legacy in [False, True]:
       for execution in ['workflow','session','default']:
        for style in ['fresh','chosen','old','empty','own','external','invalid','null']:
            if style=='invalid' and execution!='workflow':continue
            if style=='null' and ext!='json':continue
            doc=fixture(execution,legacy,style)
            name=f'{ext}-{legacy}-{execution}-{style}.{ext}'
            (directory/name).write_text(encode(doc,ext))
            if style in ('chosen','old'):actions=['replace','clear','clear2','after','bad','clear3','utf8']
            elif style in ('own','external','invalid'):actions=['first']
            else:actions=['first','replace','clear','clear2','bad','other','after','bad2','clear3','utf8']
            for action in actions:
                choice={'first':'cheap','replace':'equal','after':'cheap','utf8':'э/~','bad':'missing','bad2':'missing'}.get(action)
                post={'model':'э/~'} if action=='other' else {'role_models':{'fixed':choice}}
                tag=f'{ext}/{"providers" if legacy else "models"}/{execution}/{style}/{action}'
                rows.append(dict(case=tag,file=name,selector=[],post=post))
    (directory/'cases.jsonl').write_text(''.join(j(x)+'\n' for x in rows))
    return rows
def run(which,directory,exe):
    cases=prepare(directory)
    sp.run([exe,'--exact','app_server::config_builder::tests::arch32::arch32_writer_matrix','--test-threads=1'],check=True,
        env={**os.environ,'ARCH32_LAB':str(directory)},timeout=70, stdout=sp.DEVNULL)
    result=list(map(json.loads,(directory/'results.jsonl').read_text().splitlines()))
    assert len(cases)==len(result)
    counts=Counter()
    states={}
    for row,d in zip(cases,result):
        tag=row['case']
        assert d['case']==tag
        ext,spelling,execution,style,action=tag.split('/')
        legacy=spelling=='providers'
        doc=fixture(execution,legacy,style)
        workflow=execution=='workflow'
        prev,selected,inner=states.get(row['file'],('cheap' if style in ('chosen','old') else None,'main',style in ('chosen','old') or workflow))
        err=d['proposal'].get('error')
        expected_error=None
        if style=='invalid':
            expected_error=GUARD
            assert GUARD in d['before']['error'],tag
        elif style in ('own','external'):
            expected_error='read-only'
            assert d['before']['roles'][1][2] is False,tag
        elif workflow and which=='before' and not prev and action not in ('other','clear','clear2','clear3'):
            expected_error=GUARD
        elif action.startswith('bad'):expected_error='unknown model alias'
        if expected_error:
            assert err and expected_error in err and d['same_bytes'],(which,tag,expected_error,err)
            assert d['parent']==d['before'],(which,tag)
            counts['unchanged-refusal/'+('invalid-source' if style=='invalid' else 'read-only' if style in ('external','own') else 'workflow-route' if expected_error==GUARD else 'unknown')]+=1
        else:
            assert not err,(which,tag,err)
            if action=='other':
                selected=row['post']['model']
            else:
                prev=row['post']['role_models']['fixed']
                if prev is None:inner=workflow
            assert d['proposal']==d['parent'],(which,tag,'save-reload disagreement',d['proposal'],d['parent'])
            counts['saved/'+execution]+=1
            if workflow and action in ('first','after','clear2','other'):counts['workflow/'+action]+=1
        if style in ('invalid','own','external'):continue
        states[row['file']]=(prev,selected,inner)
        assert d['parent']['effective']==selected and d['parent']['permissions']=='normal',(which,tag,d['parent'])
        assert d['child']['effective']==(prev or selected),(which,tag,d['child'])
        assert d['child']['permissions']==('normal' if style=='empty' else 'plan'),(which,tag)
        if style!='empty':assert d['child']['tools']==['read_file'],(which,tag)
        assert d['parent']['roles'][1][:3]==['fixed',prev,True],(which,tag,d['parent']['roles'])
        saved=decode(d['disk'],ext)
        expected_roles=doc['agent_control']['roles']
        expected_role=expected_roles[1]
        config=expected_role['config']
        if style!='null' or (workflow and which=='after'):
            config.pop('model',None)
        config.pop('active_provider',None)
        if prev is not None:
            (config if inner else expected_role)['model']=prev
        assert saved['agent_control']['roles']==expected_roles,(which,tag,saved['agent_control']['roles'],expected_roles)
        assert saved[spelling]==doc[spelling],(which,tag)
        assert saved['active_provider' if legacy else 'model']==selected,(which,tag)
    return result,dict(sorted(counts.items()))
def main():
    with tempfile.TemporaryDirectory(prefix='workflow-pre-') as pre,tempfile.TemporaryDirectory(prefix='workflow-post-') as post:
        a,x=run('before',Path(pre),BINS[0])
        b,y=run('after',Path(post),BINS[1])
        assert len(a)==len(b)
        plain=red_first=red_after=0
        pairs=Counter()
        for old,new in zip(a,b):
            tag=old['case']
            assert new['case']==tag
            ext,spelling,execution,style,action=tag.split('/')
            if execution!='workflow':
                assert old==new,tag
                plain+=1
            elif action in ('first','after') and style not in ('invalid','own','external'):
                assert GUARD in old['proposal']['error'] and 'error' not in new['proposal'],tag
                pairs[ext+'/'+action]+=1
        print(json.dumps({'cases_per_side':len(a),'before':x,'after':y,'unchanged_plain':plain,'routing_red_to_green':dict(pairs)},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
