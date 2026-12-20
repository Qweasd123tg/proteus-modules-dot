#!/usr/bin/env python3
"""Verify Android Git checkouts with real Git conversion on Linux/WSL.

Pass SCRATCH STOCK_ATTRIBUTES PATCH CURRENT_STACK PINNED_SOURCE. The current
stack supplies native.sh, apk.sh and forge; the pinned source supplies all
branding files and the verifier. All writes and Git actions are disposable.
"""
import os, pathlib, shutil, subprocess, sys, tempfile
P=pathlib.Path
base=P(sys.argv[1]).resolve()
base.mkdir(exist_ok=True, parents=True)
assert not any(base.iterdir()), "use an empty scratch directory"
stock_attributes=P(sys.argv[2]).resolve()
patch=P(sys.argv[3]).resolve()
current=P(sys.argv[4]).resolve()
source=P(sys.argv[5]).resolve()
verify=source/'scripts/sync_desktop.py'
branding=source/'branding'
expected = {p.relative_to(branding):p.read_bytes() for p in branding.rglob('*') if p.is_file()}
assert len(expected)==14
assert len(expected[P('desktop.json')])>10

def put(path,data,exe=False):
    path.parent.mkdir(parents=True,exist_ok=True)
    if isinstance(data,str): data=data.encode()
    path.write_bytes(data)
    if exe: path.chmod(0o755)

env={**os.environ,'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':'/dev/null'}
def run(args,cwd,good=True,env_=env):
    p=subprocess.run(list(map(str,args)),cwd=cwd,env=env_,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    if good is not None: assert (p.returncode==0)==good,(cwd,args,p.returncode,p.stdout,p.stderr)
    return p

fixture=base/'input'
fixture.mkdir()
run(['git','init','-q'],fixture)
run(['git','config','core.autocrlf','false'],fixture)
put(fixture/'.gitattributes',stock_attributes.read_bytes())
put(fixture/'scripts/forge',(current/'scripts/forge').read_bytes(),True)
put(fixture/'gpui-lab/native.sh',(current/'gpui-lab/native.sh').read_bytes(),True)
put(fixture/'gpui-lab/apk.sh',(current/'gpui-lab/apk.sh').read_bytes(),True)
put(fixture/'scripts/sync_desktop.py',verify.read_bytes())
for name,v in expected.items(): put(fixture/'branding'/name,v)
run(['git','add','.'],fixture)
commit=['git','-c','user.email=fixture@example.invalid','-c','user.name=Fixture','commit','-qm']
run([*commit,'stock'],fixture)
stock=run(['git','rev-parse','HEAD'],fixture).stdout.decode().strip()
old_attributes=(fixture/'.gitattributes').read_bytes()
run(['git','apply','--check','--whitespace=error',patch],fixture)
run(['git','apply','--whitespace=error',patch],fixture)
run(['git','apply','--check','--reverse',patch],fixture)
run(['git','apply','--reverse',patch],fixture)
assert (fixture/'.gitattributes').read_bytes()==old_attributes
run(['git','apply',patch],fixture)
run(['git','add','.gitattributes'],fixture)
run([*commit,'new'],fixture)
patched=run(['git','rev-parse','HEAD'],fixture).stdout.decode().strip()
assert run(['git','diff','--name-only',stock,patched],fixture).stdout==b'.gitattributes\n'
abi_outputs={}
forms=[]

def env_for(p):
    forge=p/'home'/'bin'/'forge'
    put(forge,'#!/bin/bash\nif [[ "$1" == --forge-version ]]; then echo "forge v0.1.4 fixture"; else printf "%s\\n" "$@"; fi\n',True)
    return {**env,'FORGE_HOME':str(forge.parent.parent),'FORGE_CARGO':'/bin/true','FORGE_RUSTC':'/bin/true','PROTEUS_FORGE_BINARY':''}

def verify_case(p, expected_broken):
    tree=run(['git','status','--porcelain'],p)
    assert not tree.stdout, tree.stdout
    output=run([sys.executable,'scripts/sync_desktop.py'],p,good=not expected_broken)
    script=p/'scripts/forge'
    bridge=run(['bash','-c','exec ./scripts/forge --fixture-ordinary-tool-subcommand x86_64-android'],p,good=not expected_broken,env_=env_for(base/'tool'))
    assert (p/'gpui-lab/apk.sh').read_bytes()==(fixture/'gpui-lab/apk.sh').read_bytes()
    assert (p/'gpui-lab/native.sh').read_bytes()==(fixture/'gpui-lab/native.sh').read_bytes()
    if expected_broken:
        assert b'Desktop snapshot differs' in output.stderr
        assert script.read_bytes().startswith(b'#!/usr/bin/env bash\r\n')
        assert b'bash\\r' in bridge.stderr or b'bash\r' in bridge.stderr, bridge.stdout+bridge.stderr
        assert any((p/'branding'/name).read_bytes()!=val for name,val in expected.items() if name.suffix!='.png')
    else:
        assert b'Verified Desktop resources' in output.stdout
        assert bridge.stdout==b'--fixture-ordinary-tool-subcommand\nx86_64-android\n'
        assert script.read_bytes()==(fixture/'scripts/forge').read_bytes()
        assert all((p/'branding'/name).read_bytes()==val for name,val in expected.items())
    assert all((p/'branding'/name).read_bytes()==val for name,val in expected.items() if name.suffix=='.png')

for mode in ('true','false','input'):
    for name,rev in (('old',stock),('new',patched)):
        p=base/f'{mode}-{name}'
        run(['git','clone','--no-checkout','-q','-c',f'core.autocrlf={mode}',fixture,p],base)
        run(['git','checkout','-q','--detach',rev],p)
        verify_case(p,mode=='true' and name=='old')
        forms.append(p)
print(f'ANDROID_WSL_CHECKOUT_ATTR_CASES={len(forms)}; actual Git checkout, exact hash verifier and Bash wrapper; all 14 branding files preserved in supported checkouts')
