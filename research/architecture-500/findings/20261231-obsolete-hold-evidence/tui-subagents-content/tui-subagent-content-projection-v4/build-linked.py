from pathlib import Path
import subprocess,os
r=Path('<RESTORED_ROOT>')
d=Path('<PHASE_ROOT>/tui-subagent-content-projection-v4')
base=r/'tui-target/debug/build'
rust=str(r/'rust-1.100.1/bin/rustc')
args=[rust,'--edition=2024','-O','-C','codegen-units=1','-o',str(d/'linked'),str(d/'linked.rs')]
for libdir in base.glob('*/*/out'):
 args.extend(['-L','dependency='+str(libdir)])
 if list(libdir.glob('*.a')):args.extend(['-L','native='+str(libdir)])
args.extend(['--extern','opencode_store='+str(d/'libopencode_store.rlib')])
for crate,h in [('opencode_api','066912a4cea11935'),('tokio','fc040981a7e67360'),('serde_json','1ca67bd20d90487c'),('opencode_util','4ba03ccc66059fa7')]:
 f=next(base.glob(f'*/*/out/lib{crate}-{h}.rlib'));args.extend(['--extern',f'{crate}={f}'])
rg=next(base.glob('*/*/out/libregex-*.rlib'));args.extend(['--extern',f'regex={rg}'])
env=os.environ.copy();env['LIBRARY_PATH']=str(r/'tui-sysroot/usr/lib/x86_64-linux-gnu')
p=subprocess.run(args,env=env);raise SystemExit(p.returncode)
