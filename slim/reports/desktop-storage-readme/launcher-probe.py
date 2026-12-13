"""Offline Portable launcher regression probes: no Rust builds or backend invocation."""
import json, os, pathlib, shutil, subprocess, sys, tempfile, tomllib
from pathlib import Path
root=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(root/'scripts'))
from test_release_shortcut import offline_shell_env

def check(name,profile, included=None,args=(),path=None,change=False,expect_request=False):
    with tempfile.TemporaryDirectory() as tmp:
        lab=Path(tmp)
        env=dict(offline_shell_env(lab),XDG_STATE_HOME=str(lab/'state'),XDG_CONFIG_HOME=str(lab/'xdg'))
        if path is not None: env['PROTEUS_CONFIG_PATH']=path
        cfg=lab/'xdg/Proteus-harness/configs'
        cfg.mkdir(parents=True)
        dest=cfg/'config.toml'
        dest.write_bytes(profile.encode())
        if included is not None: (cfg/'store.toml').write_bytes(included.encode())
        bundle=lab/'share/configs'
        bundle.mkdir(parents=True)
        (bundle/'config.toml').write_text('[modules]\nsession_storage = "conversation"\n')
        source=root/'scripts'
        shutil.copy2(source/'portable/proteus-native', lab/'proteus-native')
        shutil.copy2(source/'portable/system_proxy.py',lab/'share/system_proxy.py')
        shutil.copy2(source/'settings-migration.py',lab/'share/settings-migration.py')
        (lab/'bin').mkdir()
        client=lab/'bin/proteus-native'
        client.write_text('#!/bin/sh\necho ClientStub\n')
        client.chmod(0o755)
        for attempt in (1,2):
            result=subprocess.run(['sh',str(lab/'proteus-native'),*args],cwd=lab,env=env,text=True,capture_output=True,check=True)
            assert result.stdout.strip()=='ClientStub', (name,result.stdout,result.stderr)
            if expect_request: assert 'choose an existing storage export' in result.stderr, (name,result.stderr)
            else: assert not result.stderr, (name,result.stderr)
            data=dest.read_bytes()
            manifests=list((lab/'state').glob('Proteus-settings-backups/*/manifest.json'))
            if change:
                assert len(manifests)==1
                backup=next((Path(old) for old,new in json.loads(manifests[0].read_bytes()).items() if new==str(dest)))
                assert backup.read_bytes()==profile.encode()
                parsed=tomllib.loads(data.decode())
                assert parsed['modules']['session_storage']=='conversation'
                assert parsed['components']['session-storage']['exports']['session_storage']=={'conversation':{}}
            else: assert data==profile.encode() and not manifests, (name,data,manifests)
            if included is not None:
                assert (cfg/'store.toml').read_bytes()==included.encode()
            if attempt==1: previous=data
            else: assert data==previous
    return dict(scenario=name,stored_backup_and_added=change,explicit_choice_required=expect_request,starts=2)

missing='[modules]\ncontext = "simple"\n'
include='include = ["store.toml"]\n'+missing
rows=[check('default_unconfigured',missing,change=True),check('included_unconfigured',include,'[modules]\nworkflow="example"\n',change=True),
      check('explicit_argument',missing,args=['--choose-workspace']),check('config_path_empty',missing,path=''),check('config_path_set',missing,path='a.toml')]
for name in ('jsonl','sqlite','conversation','my_store'):
    chosen='[modules]\nsession_storage = "'+name+'"\n'
    rows.extend([check('explicit_'+name,chosen),check('include_'+name,include,chosen)])
for declared in ('[components.session-storage]\ncommand = "custom"\n', '[components.custom.exports.session_storage.store]\n'):
    shape='component' if 'command =' in declared else 'export'
    rows.extend([check('declared_'+shape,missing+declared,expect_request=True),check('include_declared_'+shape,include,declared,expect_request=True)])
print(json.dumps(dict(cases=len(rows),starts=sum(r['starts'] for r in rows),client_stub=True,rows=rows),indent=2))
