#!/usr/bin/env python3
"""Compare full serialized Git changes and the retained stage-string capacity on identical real worktrees."""
import json, os, pathlib, subprocess, sys, tempfile
repo, patch, artifacts, rustc = map(os.path.abspath,sys.argv[1:])
P=pathlib.Path
pin='7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41'
g=P('crates/proteus-core/src/app_server/http/workspace/git')
def src(p): return subprocess.check_output(['git','-C',repo,'show',pin+':'+str(p)],text=True)
def shell(a,cwd,**kw):return subprocess.run(a,cwd=cwd,check=True,**kw)
def git(path,*args):return shell(['git','-c','user.name=Fixture','-c','user.email=fixture@example.invalid',*args],path,stdout=subprocess.DEVNULL)
libs={v['target']['name']:p for v in map(json.loads,open(artifacts)) if v.get('reason')=='compiler-artifact' for p in v['filenames'] if p.endswith('.rlib')}
with tempfile.TemporaryDirectory() as temp:
    tmp=P(temp); probe=tmp/'probe';probe.mkdir()
    for ver in ['old','new']:
        d=probe/ver; gitdir=d/'git';gitdir.mkdir(parents=True)
        git_src=src(g.with_suffix('.rs'))
        pars=git_src[git_src.index('fn repository('):git_src.index('// Deleted files')]
        for n in ('command','history','log','revision','stats','status'):
            (gitdir/(n+'.rs')).write_text(src(g/(n+'.rs')))
        if ver=='new':
            # Apply exact production diff to same tree before copying back; no patch reimplementation.
            raw=d/g/'status.rs';raw.parent.mkdir(parents=True);raw.write_text(src(g/'status.rs'))
            shell(['git','apply',patch],d)
            (gitdir/'status.rs').write_bytes(raw.read_bytes())
        with (gitdir/'status.rs').open('a') as f:
            f.write('''
pub(super) fn probe(root:&Path)->anyhow::Result<(Vec<u8>,usize,usize)> {
 let changes=changes(root)?;
 let cap=changes.entries.iter().map(|entry|entry.index.capacity()).sum();
 Ok((serde_json::to_vec(&changes)?,changes.entries.len(),cap))
}
''')
        (d/'git.rs').write_text('use std::path::{Path,PathBuf};use anyhow::{Result,ensure};use command::{os,read,run};\nmod command;mod history;mod log;mod revision;mod stats;mod status;\n'+pars+'\npub(super) fn probe(p:&Path)->anyhow::Result<(Vec<u8>,usize,usize)>{status::probe(p)}')
        owner=src(g.parent.with_suffix('.rs'))
        constants=owner[owner.index('const MAX_ENTRIES'):owner.index('pub(super) struct WorkspaceEntry')]
        (d/'mod.rs').write_text(constants+'\nmod git;pub(super) fn probe(p:&std::path::Path)->anyhow::Result<(Vec<u8>,usize,usize)>{git::probe(p)}')
    (probe/'main.rs').write_text('''#![allow(dead_code)]
mod old; mod new;
fn main()->anyhow::Result<()>{
 let x=std::env::args().nth(1).unwrap();let p=std::path::Path::new(&x);
 let (o,n,oc)=old::probe(p)?;let (v,m,vc)=new::probe(p)?;
 assert_eq!(o,v);assert_eq!(n,m);assert_eq!(vc,0);println!("rows={n} bytes={} old_capacity={oc} new_capacity={vc}",o.len());Ok(())
}
''')
    args=[rustc,'--edition=2024','-O','-Awarnings','-L','dependency='+str(P(libs['serde']).parent)]
    for name in ['anyhow','bytes','serde','serde_json','proteus_contracts']:args+=['--extern',name+'='+libs[name]]
    shell(args+['main.rs','-o','check'],probe)
    def ck(label,path): print(label,subprocess.check_output([str(probe/'check'),str(path)],text=True).strip(),flush=True)
    for form in ['sha1','sha256']:
        wt=tmp/form;wt.mkdir();ck(form+' empty directory',wt);git(wt,'init','-q','--object-format='+form)
        ck(form+' empty repository',wt);(wt/'first').write_text('untracked\n');ck(form+' untracked',wt);git(wt,'add','--','first')
        ck(form+' staged, unborn HEAD',wt);git(wt,'commit','-qm','baseline');ck(form+' clean HEAD',wt)
        (wt/'first').write_text('new\ntext\n');ck(form+' modified',wt)
        git(wt,'mv','--','first','renamed');ck(form+' rename',wt)
        (wt/'renamed').unlink();ck(form+' staged rename + delete',wt)
        for n in range(1040):(wt/f'file-{n:04}').write_text('plain\n')
        git(wt,'add','-A');ck(form+' capped',wt)
        conflict=tmp/(form+'-conflict');conflict.mkdir();git(conflict,'init','-q','-b','fixture-main','--object-format='+form)
        f=conflict/'both';f.write_text('base\n');git(conflict,'add','both');git(conflict,'commit','-qm','base')
        git(conflict,'switch','-qc','other');f.write_text('other\n');git(conflict,'commit','-qam','other');git(conflict,'switch','-q','fixture-main')
        f.write_text('current\n');git(conflict,'commit','-qam','current')
        args=['git','-c','user.name=Fixture','-c','user.email=fixture@example.invalid','merge','--no-edit','other']
        assert subprocess.run(args,cwd=conflict,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==1
        assert len(subprocess.check_output(['git','ls-files','-u'],cwd=conflict).splitlines())==3
        ck(form+' unmerged (three stages)',conflict)
