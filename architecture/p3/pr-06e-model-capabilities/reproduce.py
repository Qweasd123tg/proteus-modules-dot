"""Build the same tiny reader against an exact prepared 06a and 06e Core checkout.
Requires pinned Rust/Cargo and the source dependencies cached for offline builds.
Writes only into a new temporary directory; leaves it for inspection.
"""
import argparse, json, os, shutil, subprocess, tempfile
from pathlib import Path

from verify_reader import compare

p=argparse.ArgumentParser()
p.add_argument('before', type=Path)
p.add_argument('after', type=Path)
p.add_argument('--scratch',type=Path,help='parent of a new temporary Cargo workspace, default system temp')
args=p.parse_args(); here=Path(__file__).resolve().parent
pre='5a379cca4edc236a2994a8ce2c8294b00237d513'
post='de76e360a84d3ba5f73d9a539008a02c9cdceeb9'
work=Path(tempfile.mkdtemp(prefix='proteus-06e-reader-',dir=args.scratch))
binaries=[]
for key,root,pin,crate in [('before',args.before,pre,'proteus-contracts'), ('after',args.after,post,'proteus-model-contracts')]:
    root=root.resolve()
    if subprocess.check_output(['git','-C',str(root),'write-tree'],text=True).strip()!=pin:
        raise ValueError('wrong indexed source tree: '+str(root))
    subprocess.run(['git','-C',str(root),'diff','--quiet','--'],check=True)
    pkg=work/key; (pkg/'src').mkdir(parents=True)
    code=(here/'reader.rs').read_text()
    # Do not use flags shared across packages/dependencies in the generated project.
    code=code.replace('#[cfg(legacy_contracts)]','#[cfg(feature = "legacy")]').replace('#[cfg(not(legacy_contracts))]','#[cfg(not(feature = "legacy"))]')
    (pkg/'src/main.rs').write_text(code)
    dep=str(root/'crates'/crate)
    (pkg/'Cargo.toml').write_text('[workspace]\n[package]\nname="caps-reader"\nversion="0.0.0"\nedition="2024"\n[features]\nlegacy=[]\n[dependencies]\n'+crate+'={path='+json.dumps(dep)+'}\nserde_json={version="1",features=["preserve_order"]}\n')
    shutil.copyfile(root/'Cargo.lock',pkg/'Cargo.lock') # resolve fixture's own entry in this copy
    env=os.environ.copy(); env.update(CARGO_TARGET_DIR=str(pkg/'target'),CARGO_BUILD_JOBS='2')
    normal=['cargo','build','--offline','--manifest-path',str(pkg/'Cargo.toml')]
    if key=='before': normal+=['--features','legacy']
    subprocess.run(normal,env=env,check=True); subprocess.run(normal+['--locked'],env=env,check=True)
    binaries.append(pkg/'target/debug/caps-reader')
print(json.dumps(compare(*binaries),indent=2))
print('Outputs: '+str(work))
