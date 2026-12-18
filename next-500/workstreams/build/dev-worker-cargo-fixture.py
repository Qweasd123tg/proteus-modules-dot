import hashlib, json, os, pathlib, shutil, subprocess, sys, tempfile, time
from collections import Counter
B=pathlib.Path(sys.argv[1])
with tempfile.TemporaryDirectory(prefix="w86-fixture-") as t:
 t=pathlib.Path(t); tc=t/"cargo-home"
 a=t/"core-gate"/"modules"; b=t/"modules-gate"/"modules"
 a.mkdir(parents=True)
 n=4
 a.joinpath("Cargo.toml").write_text('[workspace]\nresolver="2"\nmembers='+json.dumps([f'w{i}' for i in range(n)])+'\n[profile.dev]\ndebug="line-tables-only"\n')
 for i in range(n):
  p=a/f'w{i}';(p/'src').mkdir(parents=True)
  (p/"Cargo.toml").write_text(f'[package]\nname="sample-worker-{i}"\nversion="0.1.0"\nedition="2024"\n')
  (p/'src/main.rs').write_text(f'fn main() {{ println!("worker {i}"); }}\n')
 env={**os.environ,"PATH":str(B)+os.pathsep+os.environ["PATH"],"CARGO_HOME":str(tc),
      "CARGO_NET_OFFLINE":"true","CARGO_INCREMENTAL":"0","CARGO_BUILD_JOBS":"2"}
 subprocess.run(['cargo','generate-lockfile','--offline'],cwd=a,env=env,check=True)
 shutil.copytree(a,b)
 command=['cargo','build','--offline','--locked','--profile','dev','--message-format=json-render-diagnostics']
 for i in range(n):command+=['-p',f'sample-worker-{i}']
 command+=['--bins']
 def run(name, root, target):
  wall=time.monotonic()
  p=subprocess.run(command,cwd=root,env=env|{"CARGO_TARGET_DIR":str(target)},text=True,capture_output=True,check=True)
  records=[json.loads(l) for l in p.stdout.splitlines()]
  assert sum(record.get("success") is True for record in records if record.get("reason")=="build-finished")==1
  chosen={d["target"]["name"]:d for d in records if d.get("executable") and d["target"]["kind"]==["bin"] and d["profile"]["test"] is False}
  assert len(chosen)==n
  outcome={}
  for key,d in chosen.items():
   exe=pathlib.Path(d["executable"])
   assert path_in(exe,target) and exe.is_file() and os.access(exe,os.X_OK)
   value=subprocess.check_output([exe],env=env,text=True).strip()
   outcome[key]=(hashlib.sha256(exe.read_bytes()).hexdigest(),value,exe.stat().st_size)
  print(name,"fresh",dict(Counter(d["fresh"] for d in chosen.values())),"wall-small-seconds",round(time.monotonic()-wall,3),"bytes",sum(o[2] for o in outcome.values()))
  return outcome,Counter(d["fresh"] for d in chosen.values())
 def path_in(exe,target): return target in exe.parents
 x,f=run("isolated-a",a,t/"target-a"); y,g=run("isolated-b",b,t/"target-b"); z,h=run("same-checkout-and-target",a,t/"target-a")
 assert f==g=={False:n} and h=={True:n} and z==x
 assert {k:v[1] for k,v in x.items()}=={k:v[1] for k,v in y.items()}
 print("checkout-A-vs-B byte-identical binaries",sum(x[k][0]==y[k][0] for k in x),"/",n)
