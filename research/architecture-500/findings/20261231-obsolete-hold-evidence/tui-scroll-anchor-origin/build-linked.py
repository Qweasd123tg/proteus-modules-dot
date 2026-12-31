from pathlib import Path
import subprocess,os
r=Path(os.environ["RESTORED_ROOT"]).resolve();d=Path(os.environ["ANCHOR_WORK_DIR"]).resolve();base=r/'tui-target/debug/build'
args=[str(r/'rust-1.100.1/bin/rustc'),'--edition=2024','-O','-C','codegen-units=1','--test','-o',str(d/'linked'),str(d/'fixture.rs')]
for libdir in sorted(base.glob('*/*/out')):
 args.extend(['-L','dependency='+str(libdir)])
 if list(libdir.glob('*.a')):args.extend(['-L','native='+str(libdir)])
for crate,h in [('opentui','b8e2db49aee3104d'),('opencode_store','ed72e5b59f36a30e')]:
 f=next(base.glob(f'*/*/out/lib{crate}-{h}.rlib'));args.extend(['--extern',f'{crate}={f}'])
env=os.environ.copy();env['LIBRARY_PATH']=str(r/'tui-sysroot/usr/lib/x86_64-linux-gnu');env['OPENTUI_LIB_DIR']=str(r/'tui-cumulative/packages/cli-rs/.opentui/v0.9.15/host');args.extend(['-L','native='+env['OPENTUI_LIB_DIR']])
raise SystemExit(subprocess.run(args,env=env).returncode)
