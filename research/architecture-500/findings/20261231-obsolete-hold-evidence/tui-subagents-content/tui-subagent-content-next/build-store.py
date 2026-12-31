from pathlib import Path
import subprocess,os
r=Path('<RESTORED_ROOT>')
d=Path('<PHASE_ROOT>/tui-subagent-content-next')
base=r/'tui-target/debug/build'
rust=str(r/'rust-1.100.1/bin/rustc')
args=[rust,'--edition=2024','--crate-type=rlib','--crate-name=opencode_store','-O','-C','codegen-units=1','-C','metadata=subagentcontentphase','-D','unsafe_code','-D','unused_must_use','-o',str(d/'libopencode_store.rlib'),str(d/'store/lib.rs')]
for libdir in base.glob('*/*/out'):
 args.extend(['-L','dependency='+str(libdir)])
 if list(libdir.glob('*.a')): args.extend(['-L','native='+str(libdir)])
for crate,h in [('serde_json','1ca67bd20d90487c'),('opencode_api','066912a4cea11935'),('futures_util','8885de15293e4e13'),('serde','e05fac320d0054c5'),('log','02608175d975cfbc'),('opencode_util','4ba03ccc66059fa7'),('tokio_util','468129279d945299'),('indexmap','e9f8c42f0dd4586b'),('tokio','fc040981a7e67360')]:
 f=next(base.glob(f'*/*/out/lib{crate}-{h}.rlib'));args.extend(['--extern',f'{crate}={f}'])
env=os.environ.copy();env['LIBRARY_PATH']=str(r/'tui-sysroot/usr/lib/x86_64-linux-gnu')
p=subprocess.run(args,env=env);raise SystemExit(p.returncode)
