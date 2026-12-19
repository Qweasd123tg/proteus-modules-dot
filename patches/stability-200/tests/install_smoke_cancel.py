import json,os,pathlib,signal,subprocess,sys,tempfile,time
fs=["scripts/install-smoke.sh","scripts/install-smoke-env.sh"]
stock,fixed=([ (pathlib.Path(base)/path).read_text() for path in fs ] for base in sys.argv[1:3])
for src,label in [(stock,"old"),(fixed,"new")]:
 for target in fs:
  for sig,expected in [(None,1),(signal.SIGHUP,129),(signal.SIGINT,130),(signal.SIGTERM,143)]:
   with tempfile.TemporaryDirectory(prefix="proteus-smoke-signal-fixture-") as td:
    root=pathlib.Path(td); scripts=root/"scripts"; scripts.mkdir(); (root/"tmp").mkdir()
    for path,content in zip(fs,src):
     (root/path).write_text(content)
    (root/"configs").mkdir()
    (root/"configs/config.toml").write_text("fixture=true\n")
    fd=os.open(root/"install.sh",os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o700)
    with os.fdopen(fd,"w") as out:
     out.write('#!/bin/sh\nprintf ready > "$FIX_ROOT/ready"\nwhile ! test -f "$FIX_ROOT/go"; do sleep .02; done\nexit 0\n')
    env={"PATH":os.defpath,"FIX_ROOT":str(root),"TMPDIR":str(root/"tmp"),"HOME":str(root)}
    p=subprocess.Popen(["/bin/sh",str(root/target)],cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
    try:
     until=time.monotonic()+3
     while not (root/"ready").exists():
      assert p.poll() is None,"failed before harmless installer"
      assert time.monotonic()<until
      time.sleep(.005)
     if sig: p.send_signal(sig)
     (root/"go").touch()
     out,err=p.communicate(timeout=3)
     guess=expected if label=="new" else 1
     assert p.returncode==guess,(label,target,sig,p.returncode,out,err)
     assert not list((root/"tmp").iterdir()),(label,sig,list((root/"tmp").iterdir()))
     extra=b"changed the inherited external configuration" in err
     if target.endswith("-env.sh") and sig:
      assert extra==(label=="old"), (label,sig,err)
     print(label,target,sig.name if sig else "no signal",p.returncode,"continued-to-canary" if extra else "")
    finally:
     if p.poll() is None:
      os.killpg(p.pid,signal.SIGKILL)
      p.communicate(timeout=3)

