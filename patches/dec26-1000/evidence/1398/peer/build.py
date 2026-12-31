from pathlib import Path
import subprocess
d=Path("/tmp/render-gallery-peer")
base=Path('/workspace/scratch/3ba0fff8d310/restored/tui-target/debug/build')
rust='/workspace/scratch/3ba0fff8d310/restored/rust-1.100.1/bin/rustc'
args=[rust,'--edition=2024','-O','-C','codegen-units=1','-o',str(d/'fixture'),str(d/'fixture.rs')]
for out in base.glob('*/*/out'):
 args.extend(['-L','dependency='+str(out)])
 if list(out.glob('*.a')):args.extend(['-L','native='+str(out)])
for crate,h in [('opencode_api','066912a4cea11935'),('opencode_ui','ae2f4325784e3cca'),('serde_json','1ca67bd20d90487c'),('serde','5465f8fb7bda9b87'),('opencode_util','4ba03ccc66059fa7'),('base64','5dc7752661459934'),('indexmap','e9f8c42f0dd4586b'),('memchr','443d177b3c11c421'),('regex','f71588ca95679f2f')]:
 f=next(base.glob(f'*/*/out/lib{crate}-{h}.rlib'));args.extend(['--extern',f'{crate}={f}'])
subprocess.run(args,check=True)
