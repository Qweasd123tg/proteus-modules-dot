"""Check the small source-equivalence argument from a pair of local object stores.
No build or execution of Proteus. Stores must contain the exact indexed trees.
"""
import argparse,re,subprocess
from pathlib import Path

C0='de76e360a84d3ba5f73d9a539008a02c9cdceeb9'
C1='837e54817286e546bbe3e9f9246d78c8970747d5'
M0='1680d0ffcf30479de9b825630d52ab02dbe1e39c'
M1='4f4b462340ae91da8ae9ab8d2cb6e6757b5c474f'

def command(repo,*args):return subprocess.check_output(['git','--git-dir',str(repo),*args],text=True)
def blob(repo,t,p):return command(repo,'show',t+':'+p)
def same(repo,old,new,paths):
    for p in paths: assert blob(repo,old,p)==blob(repo,new,p),p
def slice_between(s,a,b):
    j=s.index(a)
    return s[j:s.index(b,j+len(a))].strip()
def check(core,modules):
    c='crates/proteus-contracts/src/'
    a='model/model-pack/src/adapters/'
    same(core,C0,C1,['Cargo.lock','Cargo.toml','crates/proteus-contracts/Cargo.toml',c+'domain/tool.rs',c+'model_standard/shaper.rs',c+'contracts/process_model.rs'])
    same(modules,M0,M1,['Cargo.lock','Cargo.toml','model/model-pack/Cargo.toml','model/pi-provider/adapter.mjs','workflow/pi-runtime/loop.mjs'])
    p=c+'model_standard/canonical_request.rs'
    before,after=blob(core,C0,p),blob(core,C1,p)
    a1='#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]\n#[non_exhaustive]\n#[serde(deny_unknown_fields)]\npub struct CanonicalModelRequest'
    assert slice_between(before,a1,'impl CanonicalModelRequest')==slice_between(after,a1,'/// Borrowed declaration')
    v=slice_between(after,'self.tools.iter().map(|spec| ToolDefinitionRef {','        })')
    oldV=blob(modules,M0,a+'tool_view.rs')
    pairs=re.findall(r'^\s+(name|description|input_schema|surface): &spec\.\1,',v,re.M)
    assert pairs==re.findall(r'^\s+(name|description|input_schema|surface): &spec\.\1,',oldV,re.M)==['name','description','input_schema','surface']
    for target, start in [('openai','fn to_openai_tool('),('anthropic','fn to_anthropic_tool(')]:
        p=a+target+'/request.rs'; prior=blob(modules,M0,p); result=blob(modules,M1,p)
        assert prior[prior.index(start):].replace('ModelTool','ToolDefinitionRef')==result[result.index(start):],p
    print('Same v14 serialized declaration, ToolSpec, shaper, Pi, dependency manifests and provider mapping implementations.')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('core_git',type=Path);p.add_argument('modules_git',type=Path)
    a=p.parse_args();check(a.core_git,a.modules_git)
