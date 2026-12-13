"""Mixed role+catalogue change and validation ordering; invoke like verify.py."""
from verify import GUARD,fixture,preset,catalogue,j,encode,decode,Path,os,sp,BINS,tempfile,json,Counter
def prepare(path):
    rows=[]
    for ext in ['toml','json']:
      for legacy in [False,True]:
        doc=fixture('workflow',legacy,'fresh')
        models={a:dict(m,stream=True,reasoning={},reasoning_efforts=[]) for a,m in {**catalogue,'new':preset('teal')}.items()}
        for tag,post in {
            'combined':dict(models=models,role_models={'fixed':'new','sibling':'cheap'}),
            'single':dict(role_models={'fixed':'main','sibling':'cheap'}),
            'unknown-role':dict(role_models={'fixed':'cheap','zz':'missing'}),
            'missing-alias':dict(role_models={'fixed':'missing','sibling':'cheap'}),
            'wrong-alias-type':dict(role_models={'fixed':['cheap']}),
            'empty-catalogue-name':dict(models={'':models['new']},role_models={'fixed':'new'}),
            'unknown-and-missing':dict(role_models={'fixed':'missing','zz':'cheap'}),
            'parent-missing':dict(model='missing',role_models={'fixed':'cheap'})
        }.items():
            name=f'case-{len(rows)}.{ext}'
            (path/name).write_text(encode(doc,ext))
            rows.append(dict(case=f'{ext}/{"providers" if legacy else "models"}/{tag}',file=name,selector=[],post=post))
    (path/'cases.jsonl').write_text(''.join(j(x)+'\n' for x in rows))
    return rows
def run(side,exe):
    with tempfile.TemporaryDirectory(prefix='workflow-mixed-') as tmp:
        path=Path(tmp)
        cases=prepare(path)
        sp.run([exe,'--exact','app_server::config_builder::tests::arch32::arch32_writer_matrix','--test-threads=1'],check=True,
            env={**os.environ,'ARCH32_LAB':str(path)},timeout=30,stdout=sp.DEVNULL)
        result=list(map(json.loads,(path/'results.jsonl').read_text().splitlines()))
    assert len(cases)==len(result)
    for case,r in zip(cases,result):
        ext,spelling,action=r['case'].split('/')
        assert case['case']==r['case']
        err=r['proposal'].get('error')
        if side=='src' and action in ('combined','single'):
            assert not err and r['proposal']==r['parent'],(side,r['case'],err)
            alias=case['post']['role_models']['fixed']
            disk=decode(r['disk'],ext)
            sibling,child=disk['agent_control']['roles']
            assert child['config']['model']==alias and 'model' not in child and sibling['model']=='cheap' and 'model' not in sibling['config']
            assert disk['active_provider' if spelling=='providers' else 'model']=='main'
            assert r['parent']['effective']=='main' and r['child']['effective']==alias and r['child']['permissions']=='plan'
            assert r['child']['tools']==['read_file']
            assert set(disk[spelling])==set(catalogue)|({'new'} if action=='combined' else set())
            if action=='combined':assert disk[spelling]['new']['model']=='teal'
        else:
            assert err and r['same_bytes'] and r['before']==r['parent'],(side,r['case'],err)
            expected={'unknown-role':'unknown model role','unknown-and-missing':'unknown model role','missing-alias':'unknown model alias' if side=='src' else GUARD,
                'wrong-alias-type':'invalid type','empty-catalogue-name':'model aliases must not be empty','parent-missing':'is not defined'}.get(action,GUARD)
            assert expected in err,(r['case'],side,err)
    return result
def main():
    lhs,rhs=[run(side,exe) for side,exe in zip(('base','src'),BINS)]
    summary=Counter()
    for old,new in zip(lhs,rhs):
        assert old['case']==new['case']
        x,y=old['proposal'].get('error'),new['proposal'].get('error')
        if y is None:summary['assignment-fixed']+=1
        elif x==y:summary['same-error-and-bytes']+=1
        else:summary['specific-unknown-alias-and-same-bytes']+=1
    print(json.dumps(dict(summary),sort_keys=True,indent=2))
if __name__=='__main__':main()
