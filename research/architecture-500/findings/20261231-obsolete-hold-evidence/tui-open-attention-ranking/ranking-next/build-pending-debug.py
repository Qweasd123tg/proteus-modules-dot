from pathlib import Path
import subprocess,os
d=Path("<PHASE_ROOT>/tui-open-ranking-next")
base=Path('<RESTORED_ROOT>/tui-target/debug/build')
rust='<RESTORED_ROOT>/rust-1.100.1/bin/rustc'
args=[rust,'--edition=2024','-O','-C','codegen-units=1','-o',str(d/'linked-pending-debug'),str(d/'linked-pending-debug.rs')]
for libdir in base.glob('*/*/out'):
 args.extend(['-L','dependency='+str(libdir)])
 if list(libdir.glob('*.a')):args.extend(['-L','native='+str(libdir)])
for crate,h in [('opencode_api','066912a4cea11935'),('opencode_store','ed72e5b59f36a30e'),('opencode_local','516b21ad8ee4b354'),('tokio','fc040981a7e67360'),('serde_json','1ca67bd20d90487c')]:
 f=next(base.glob(f'*/*/out/lib{crate}-{h}.rlib'));args.extend(['--extern',f'{crate}={f}'])
env=os.environ.copy();env['LIBRARY_PATH']='<RESTORED_ROOT>/tui-sysroot/usr/lib/x86_64-linux-gnu'
p=subprocess.run(args,env=env);raise SystemExit(p.returncode)
