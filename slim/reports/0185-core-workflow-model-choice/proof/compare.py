"""Compare native traces for #0183 proof/cases.py; intentionally check hidden fields too."""
from pathlib import Path
from collections import Counter
import json
pre,post=(Path('lab/'+tag+'.trace').read_bytes().splitlines() for tag in ['base','src'])
cases=list(map(json.loads,Path('lab/cases.jsonl').read_text().splitlines()))
assert len(pre)==len(post)==len(cases)==521
counts=Counter()
for a,b,c in zip(pre,post,cases):
    left,right=map(json.loads,[a,b])
    case=c['case']
    assert left['case']==right['case']==case
    if a==b:
        counts['unchanged']+=1
        continue
    if 'error' in left or 'error' in right:
        assert left['error']=='detached workflow role must select its model in the child config'
        assert case.split('/')[1:3]==['role-edit','workflow']
        alias=c['edit']['roles']['workflow']
        if alias=='no-such-model':
            assert right['error']=='unknown model alias "no-such-model"'
            counts['specific-unknown-alias']+=1
        else:
            assert alias in ('main','модель/~1')
            assert [r[:4] for r in right['direct_roles'] if r[0]=='workflow']==[['workflow',alias,True,True]]
            counts['routing-fixed']+=1
        continue
    assert len(left['direct_roles'])==len(right['direct_roles'])
    removed=0
    for x,y in zip(left['direct_roles'],right['direct_roles']):
        if x==y:continue
        assert x[0] in ('workflow','workflow-fixed') and x[1:4]==[None,True,False]
        x[3]=True
        assert x==y
        fragment=f'SourceModelRole {{ name: "{x[0]}", model: None, editable: true, description: "{x[4]}", child_choice: false }}'
        assert left['unserialized_model'].count(fragment)==1
        left['unserialized_model']=left['unserialized_model'].replace(fragment,fragment.replace(': false }',': true }'))
        removed+=1
    assert removed and left==right,case
    counts['only-private-write-target']+=1
assert counts=={'unchanged':459,'specific-unknown-alias':2,'routing-fixed':4,'only-private-write-target':56}
print(json.dumps(counts,sort_keys=True,indent=2))
