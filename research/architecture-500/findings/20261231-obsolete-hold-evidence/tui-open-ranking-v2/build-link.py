from pathlib import Path
import subprocess,os
d=Path(__file__).resolve().parent
base=Path(os.environ['TUI_BUILD_OUTS'])
rust=os.environ['RUSTC']
args=[rust,'--edition=2024','-O','-C','codegen-units=1','-o',str(d/'linked'),str(d/'linked.rs')]
for libdir in base.glob('*/*/out'):
 args.extend(['-L','dependency='+str(libdir)])
 if list(libdir.glob('*.a')):args.extend(['-L','native='+str(libdir)])
args.extend(['--extern','opencode_store='+os.environ['OPENCODE_STORE_RLIB']])
for crate,h in [('opencode_api','066912a4cea11935'),('tokio','fc040981a7e67360'),('serde_json','1ca67bd20d90487c')]:
 f=next(base.glob(f'*/*/out/lib{crate}-{h}.rlib'));args.extend(['--extern',f'{crate}={f}'])
env=os.environ.copy();env['LIBRARY_PATH']=os.environ['TUI_NATIVE_LIBRARY_DIR']
p=subprocess.run(args,env=env);raise SystemExit(p.returncode)
