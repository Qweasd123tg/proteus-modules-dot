"""Run the actual OpenTUI CLI with URL attempts intercepted, no network."""
import os, pathlib, subprocess, sys, tempfile

child = """import runpy, sys, urllib.request
def fetch(*args, **kwargs): raise SystemExit('network attempted')
urllib.request.urlopen = fetch
del sys.argv[0]
runpy.run_path(sys.argv[0], run_name='__main__')
"""
with tempfile.TemporaryDirectory() as root:
    for n, source in enumerate(sys.argv[1:]):
        for value, flag in [(None,False), ("false",False), ("0",False), ("true",False), ("1",False), ("YES",False), ("on",False), ("false",True)]:
            env = dict(os.environ)
            env.pop("CARGO_NET_OFFLINE", None)
            if value is not None:
                env["CARGO_NET_OFFLINE"] = value
            args = [source, "--target", "x86_64-unknown-linux-gnu", "--cache-dir", root, "--dest", root+"/uninstalled"]
            if flag:
                args += ["--offline"]
            p = subprocess.run([sys.executable, "-B", "-c", child, *args], env=env, capture_output=True, text=True, timeout=5)
            assert p.returncode == 1
            blocked = flag or (n and value in ("true","1","YES","on"))
            assert ("Missing OpenTUI archive in offline mode" in p.stderr) if blocked else ("network attempted" in p.stderr), (value, flag, p.stderr)
            assert not any(pathlib.Path(root).iterdir())
print("16 actual OpenTUI CLI runs, no network or output created")
