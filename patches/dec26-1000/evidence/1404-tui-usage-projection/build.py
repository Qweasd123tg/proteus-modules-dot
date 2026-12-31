from pathlib import Path
import subprocess
d=Path('/tmp/tui-usage-layout')
base=Path('/workspace/scratch/3ba0fff8d310/restored/tui-target/debug/build')
rust='/workspace/scratch/3ba0fff8d310/restored/rust-1.100.1/bin/rustc'
args=[rust,'--edition=2024','-O','-C','codegen-units=1','-o',str(d/'bench'),str(d/'bench.rs')]
for out in base.glob('*/*/out'):
 args.extend(['-L','dependency='+str(out)])
for crate,h in [('opencode_api_types','01fc7080e802583e'),('serde_json','1ca67bd20d90487c')]:
 f=next(base.glob(f'*/*/out/lib{crate}-{h}.rlib'));args.extend(['--extern',f'{crate}={f}'])
subprocess.run(args,check=True)
