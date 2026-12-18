from pathlib import Path
import hashlib,json,os,shutil,subprocess,tempfile
root=Path(__file__).parent.resolve()
targets={'arm64-v8a':'aarch64-linux-android','x86_64':'x86_64-linux-android'}
pkgs={'gpui-pre-wgpu':('0.3.12','src/cosmic_text_system.rs','    pub fn new_without_system_fonts('),'gpui-mobile':('0.1.0','src/android/platform.rs','            for path in font_paths {\n            // ── Emoji font:\nlog::warn!("no system fonts found in /system/fonts/");'),'wgpu-hal':('30.0.2','src/vulkan/semaphore_list.rs','        let mut uses_timeline = false;')}
with tempfile.TemporaryDirectory(prefix='android-metadata.') as tmp:
 t=Path(tmp)
 source='registry+fixture'; lock=''
 for name,(v,p,body) in pkgs.items():
  lock+=f'[[package]]\nname = "{name}"\nversion = "{v}"\nsource = "{source}"\nchecksum = "fixture"\n\n'
 lock+='[[package]]\nname = "end"\n'
 manifests={}
 for abi,target in targets.items():
  out=[]
  for name,(v,p,body) in pkgs.items():
   if name=='wgpu-hal' and abi=='arm64-v8a': continue
   d=t/'registry'/target/name;(d/p).parent.mkdir(parents=True)
   (d/p).write_text(body);(d/'Cargo.toml').write_text(name)
   (d/'LICENSE').write_text(f'Exact locked terms {abi} {name}\n')
   out.append(dict(name=name,version=v,source=source,manifest_path=str(d/'Cargo.toml'),license='MIT'))
  manifests[target]={'packages':out}
 (t/'metadata.json').write_text(json.dumps(manifests))
 products={}
 for side in ['a','b']:
  z=t/side; sh=z/'scripts'; sh.mkdir(parents=True); p=z/'gpui-lab';shutil.copytree(root/side/'gpui-lab',p)
  (z/'LICENSE-APACHE').write_text('apache\n');(p/'assets').mkdir();
  (p/'assets/OpenCode-Mobile-MIT.txt').write_text('mit\n');(p/'assets/LICENSE-LUCIDE').write_text('lucide\n')
  (p/'Cargo.toml').write_text('[package]\n[lib]\npath = "../native"\n')
  (p/'Cargo.lock').write_text(lock)
  log=z/'trace'
  forge=sh/'forge';forge.write_text('''#!/usr/bin/env python3
import json,os,pathlib,sys
args=sys.argv[1:]
with open(os.environ['TRACE'],'a') as out: print(' '.join(args),file=out)
if args[0]=='metadata':
 assert args==['metadata','--locked','--format-version','1','--filter-platform',args[-1]]
 assert pathlib.Path('Cargo.lock').read_text().startswith('[[package]]')
 print(json.load(open(os.environ['META']))[args[-1]])
elif args[0]=='build':
 target=args[-1]
 dest=pathlib.Path(os.environ['CARGO_TARGET_DIR'])/target/'release'
 dest.mkdir(parents=True,exist_ok=True)
 (dest/'libproteus_lab.so').write_text(target)
else: assert False,args
'''.replace("print(json.load(open(os.environ['META']))[args[-1]])","print(json.dumps(json.load(open(os.environ['META']))[args[-1]]))"));forge.chmod(0o755)
  env=os.environ|{'TRACE':str(log),'META':str(t/'metadata.json'),'ANDROID_HOME':str(t/'sdk')}
  def run(*argv,ok=True):
   r=subprocess.run(argv,cwd=p,env=env,capture_output=True)
   assert (r.returncode==0)==ok,(argv,r.stdout,r.stderr)
   return r.stdout
  chosen=[]
  for abi,target in targets.items():
   receipt=t/f'{side}-{abi}.json'
   run('./native.sh',abi,*([str(receipt)] if side=='b' else []))
   notice=p/f'{abi}.notice'
   chosen.append(run('python3','notices.py',abi,str(notice),*([str(receipt)] if side=='b' else [])))
   assert abi in notice.read_text()
  lines=log.read_text().splitlines()
  assert len([l for l in lines if l.startswith('metadata ')])=={'a':4,'b':2}[side],lines
  products[side]=chosen+[(str(f.relative_to(p)),f.read_bytes()) for f in sorted((p/'build').rglob('*')) if f.is_file()]+[(p/f'{abi}.notice').read_bytes() for abi in targets]
  if side=='a':
   control=[l for l in lines if l.startswith('build ')]
  if side=='b':
   assert control==[l for l in lines if l.startswith('build ')]
   run('python3','notices.py','x86_64',str(t/'wrong'),str(t/'b-arm64-v8a.json'),ok=False)
   run('python3','notices.py','x86_64',str(t/'missing-result'),str(t/'absent.json'),ok=False)
   stand=p/'standalone.notice'
   run('python3','notices.py','x86_64',str(stand))
   assert stand.read_bytes()==(p/'x86_64.notice').read_bytes()
   assert len([l for l in log.read_text().splitlines() if l.startswith('metadata ')])==3
   log.write_text('')
   run('./native.sh','x86_64')
   assert log.read_text().splitlines()==[
    'metadata --locked --format-version 1 --filter-platform x86_64-linux-android',
    'build --manifest-path build/x86_64-linux-android/Cargo.toml --locked --release --target x86_64-linux-android'
   ]
  print(side,'first two ABI commands:',lines)
 assert products['a']==products['b']
 print('PASS: ABI-specific lock/manifest/vendor staging/lib and NOTICES bytes, selected Java root, standalone, wrong/missing receipt; metadata 4 -> 2 (hermetic Forge/native outputs)')
