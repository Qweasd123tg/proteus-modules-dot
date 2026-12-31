from pathlib import Path
import subprocess
d=Path('/tmp/tui-gallery-projection-v2');v1=Path('/tmp/tui-gallery-projection')
root=d/'check'
files=[
(v1/'scan.rs',d/'scan.rs.new','packages/cli-rs/crates/tui/src/media/scan.rs'),
(v1/'viewer.rs',d/'viewer.rs.new','packages/cli-rs/crates/tui/src/media/viewer.rs'),
(d/'model.rs',d/'model.rs.new','packages/cli-rs/crates/tui/src/media/model.rs'),
(v1/'integration.rs',v1/'integration.rs.new','packages/cli-rs/crates/tui/tests/all/media.rs')]
with open(d/'candidate-v2-full.patch','w')as f:
 for old,new,p in files:
  out=subprocess.run(['git','diff','--no-index','--',str(old),str(new)],capture_output=True,text=True).stdout.splitlines(True)
  ob=subprocess.check_output(['git','hash-object',str(old)],text=True).strip();nb=subprocess.check_output(['git','hash-object',str(new)],text=True).strip()
  out[:4]=[f'diff --git a/{p} b/{p}\n',f'index {ob}..{nb} 100644\n',f'--- a/{p}\n',f'+++ b/{p}\n']
  f.writelines(out)
  target=root/p;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(old.read_bytes())
subprocess.run(['git','apply','--check',str(d/'candidate-v2-full.patch')],cwd=root,check=True)
