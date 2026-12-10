from pathlib import Path
import subprocess, os
from hashlib import sha256
head = r'''
use std::alloc::{GlobalAlloc,Layout,System};
use std::sync::atomic::{AtomicU64,Ordering::Relaxed};
use std::io::{self,Write as IOWrite};
use std::fmt::Write;
use toml_edit::DocumentMut;
struct Count;
static N:AtomicU64=AtomicU64::new(0);
static B:AtomicU64=AtomicU64::new(0);
#[global_allocator] static A: Count=Count;
unsafe impl GlobalAlloc for Count {
 unsafe fn alloc(&self,l:Layout)->*mut u8 { N.fetch_add(1,Relaxed); B.fetch_add(l.size() as u64,Relaxed); unsafe{System.alloc(l)} }
 unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize)->*mut u8 {N.fetch_add(1,Relaxed); B.fetch_add(n as u64,Relaxed); unsafe{System.realloc(p,l,n)} }
 unsafe fn dealloc(&self,p:*mut u8,l:Layout){unsafe{System.dealloc(p,l)}}
}
fn main(){let mut cases=0;
for size in [0usize,1,9,256] {for layout in 0..4 {for keep in [false,true] {for remove in [false,true] {
 let local=match layout {0=>"",1=>"[module_config.model]\n# provider\nname = 'локальный' # keep\n",2=>"module_config = {model = {field = [1, 2]}}\n",_=>"[module_config.other]\nmode='x'\n"};
 let base=format!("{local}[tools]\nenabled=['x'] # untouched\n[components.deleted]\nx='old'\n[components.untouched]\nx='no change'\n[unmanaged]\n# leave\nvalue='stable'\n");
 let mut doc=base.parse::<DocumentMut>().unwrap();
 let mut m=String::from("[module_config.model]\nname='resolved'\n"); let mut a=String::from("[addons]\n"); let mut c=String::from("[components]\n");
 let mut ids=Vec::new();
 for i in 0..size {writeln!(m,"[module_config.fixture.id{i}]\ntext='{}'","аб".repeat(256)).unwrap();writeln!(a,"rule{i} = ['abc', 'def', '🦀']").unwrap();writeln!(c,"[components.id{i}]\ncommand='fixture'\nargs = ['one', 'two']").unwrap();ids.push(format!("id{i}"));}
 if remove {ids.push("deleted".to_string());}
 a.push_str("[tools]\nmcp_servers=[{ name = 'server', args=['x','y'] }]\n");
 let mut module_config_doc=m.parse::<DocumentMut>().unwrap();
 if size==0 {module_config_doc.as_table_mut().remove("module_config");}
 let mut managed=a.parse::<DocumentMut>().unwrap();
 let mut components=c.parse::<DocumentMut>().unwrap();
 let preserve_model_settings=keep;
 let n=N.load(Relaxed); let b=B.load(Relaxed);
'''
tail='''
 let counts=(N.load(Relaxed)-n,B.load(Relaxed)-b);
 if size==256 && layout==1 && keep && remove {eprintln!("copies/transfer allocations={} bytes={}",counts.0,counts.1);}
 let saved=doc.to_string(); let mut out=io::stdout().lock();
 out.write_all(&(saved.len() as u64).to_le_bytes()).unwrap();
 out.write_all(saved.as_bytes()).unwrap();cases+=1;
 }}}}eprintln!("cases={cases}");}
'''

# Example: python3 verify-toml-transfer.py --base /src/core --patch ready.patch \
#          --toml-edit /build/debug/deps/libtoml_edit-XXXX.rlib [--rustc /path/to/rustc]
# rlib must be the same toolchain/profile as its dependency directory. The checkout is read-only.
import argparse, tempfile, shutil
cli=argparse.ArgumentParser()
cli.add_argument('--base',required=True,type=Path)
cli.add_argument('--patch',required=True,type=Path)
cli.add_argument('--toml-edit',required=True,type=Path)
cli.add_argument('--rustc',default='rustc')
a=cli.parse_args()
REVISION='afbc6f9443d2487b1e52d23d9ef2d70ae11b3a8a'
FILE='crates/proteus-core/src/app_server/config_builder/persistence.rs'
lib=a.toml_edit.resolve();deps=lib.parent;patch=a.patch.resolve()
stock=subprocess.check_output(['git','-C',str(a.base),'show',REVISION+':'+FILE])
with tempfile.TemporaryDirectory() as tmp:
 d=Path(tmp); (d/FILE).parent.mkdir(parents=True); (d/FILE).write_bytes(stock)
 subprocess.run(['git','apply',str(patch)],cwd=d,check=True)
 variants=[('stock',stock.decode()),('after',(d/FILE).read_text())]
 for label,t in variants:
  module=t[t.index('    if preserve_model_settings {'):t.index('    if doc.get("tools")')]
  managed=t[t.index('    doc["addons"] ='):t.index('    if !component_ids.is_empty()')]
  components=t[t.index('        for id in component_ids {'):t.index('    if let Some(mut source) = outer')].rstrip()[:-1].replace('for id in component_ids','for id in &ids').replace('.context("config components must be a table")?', '.expect("config components must be a table")')
  src=d/('probe-'+label+'.rs');src.write_text(head+module+managed+components+tail)
  exe=d/('probe-'+label);subprocess.run([a.rustc,'--edition=2024','-A','unused_mut','-O','-L','dependency='+str(deps),'--extern','toml_edit='+str(lib),str(src),'-o',exe],check=True)
  c=subprocess.run([exe],stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True)
  print(label,c.stderr.decode().strip(),sha256(c.stdout).hexdigest()); 
  if label=='stock': base=c.stdout
  else: assert c.stdout==base
